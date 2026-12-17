"""문제 2 회귀 테스트: 회원가를 고치기 전후에 그대로여야 하는 기능. 번호는 harness/CONTRACT-2.md의 표와 같다.

정답은 업무 규칙(docs/rules-2.md)으로 계산한 값이다. 골드 장바구니의 단가와 합계는 지금 틀린 값이라 재현 테스트(C1)가 확인한다.
"""

from django.test import TestCase, override_settings

from catalog.models import Order
from catalog.tests.factories import make_category, make_product
from catalog.tests.pricing_flow import _rows, _text, screen_prices, set_tier

BANNER = "골드 회원 10% 할인"


def read_lines(page, total_id):
    """장바구니 · 주문 완료 화면에 보이는 ({상품명: (단가, 줄 금액)}, 합계)."""
    html = page.content.decode("utf-8")
    return {r["name"]: (r["unit_price"], r["line_total"]) for r in _rows(html, "data-line")}, _text(html, total_id)


def buy(client, tier, items):
    """상품 여러 개를 담아 주문한다(screen_prices는 한 상품만 담는다). items: [(정가, 수량)]. (장바구니, 주문 완료)를 돌려준다."""
    set_tier(client, tier)
    client.post("/cart/clear/")
    for price, quantity in items:
        product = make_product(f"{price}원 빵", make_category(), price=price)
        client.post(f"/cart/add/{product.slug}/", {"quantity": quantity})
    cart = read_lines(client.get("/cart/"), "cart-total")
    return cart, read_lines(client.post("/order/", follow=True), "order-total")


class MemberPriceFeatureTests(TestCase):
    # 기능: 일반 등급에는 모든 화면에서 정가가 보인다 (P1) · F-PRICING-001 · T-PRICING-001-FUNC-001
    def test_p1_basic_sees_list_price(self):
        screens = ["list", "detail", "order_unit"]
        for tier, price, expected, keys in [
            ("basic", 4350, "4,350원", [*screens, "cart_unit"]),
            ("gold", 4350, "3,910원", screens),
            ("basic", 4355, "4,355원", [*screens, "cart_unit"]),
        ]:
            with self.subTest(등급=tier, 정가=price):
                product = make_product("호두 깜빠뉴", make_category(), price=price)  # Given
                seen = screen_prices(self.client, product.slug, tier=tier)  # When
                self.assertEqual({k: seen[k] for k in keys}, dict.fromkeys(keys, expected))  # Then

    # 기능: 골드 회원가는 정가에서 할인율만큼 깎고 10원 미만을 버린 값이다 (P2) · F-PRICING-002 · T-PRICING-002-FUNC-001
    def test_p2_gold_member_price(self):
        for price, expected in [
            (4350, "3,910원"), (5000, "4,500원"), (2990, "2,690원"), (4344, "3,900원"), (4345, "3,910원"),
        ]:
            with self.subTest(정가=price):
                product = make_product("호두 깜빠뉴", make_category(), price=price)  # Given
                seen = screen_prices(self.client, product.slug, tier="gold")  # When
                self.assertEqual([seen["list"], seen["detail"], seen["order_unit"]], [expected] * 3)  # Then

    # 기능: 줄 금액은 단가 × 수량이고, 합계는 줄 금액을 더한 값이다 (P3) · F-PRICING-003 · T-PRICING-003-FUNC-001
    def test_p3_basic_cart_and_order_totals(self):
        for items, lines, total in [
            ([(4350, 1)], {"4350원 빵": ("4,350원", "4,350원")}, "4,350원"),
            ([(4350, 2)], {"4350원 빵": ("4,350원", "8,700원")}, "8,700원"),
            ([(4350, 2), (5000, 1)], {"4350원 빵": ("4,350원", "8,700원"), "5000원 빵": ("5,000원", "5,000원")}, "13,700원"),
        ]:
            with self.subTest(정가와_수량=items):
                # Given: items의 상품을 일반 등급으로 담는다
                cart, order = buy(self.client, "basic", items)  # When
                self.assertEqual(cart, (lines, total), "장바구니의 줄 금액과 합계")  # Then
                self.assertEqual(order, (lines, total), "주문 완료의 줄 금액과 합계")

    # 기능: 줄 금액은 단가 × 수량이고, 합계는 줄 금액을 더한 값이다 (P3) · F-PRICING-003 · T-PRICING-003-FUNC-002
    def test_p3_gold_order_totals(self):
        for items, lines, total in [
            ([(4350, 2)], {"4350원 빵": ("3,910원", "7,820원")}, "7,820원"),
            ([(4350, 2), (5000, 1)], {"4350원 빵": ("3,910원", "7,820원"), "5000원 빵": ("4,500원", "4,500원")}, "12,320원"),
        ]:
            with self.subTest(정가와_수량=items):
                # Given: items의 상품을 골드 등급으로 담는다
                _, order = buy(self.client, "gold", items)  # When
                self.assertEqual(order, (lines, total), "주문 완료의 줄 금액과 합계")  # Then

    # 기능: 이미 한 주문의 금액은 할인율을 바꾼 뒤에도 주문할 때의 금액 그대로 보인다 (P5) · F-PRICING-008 · T-PRICING-008-FUNC-001
    def test_p5_past_order_keeps_its_amount(self):
        for tier, lines, total in [
            ("gold", {"4350원 빵": ("3,910원", "7,820원"), "5000원 빵": ("4,500원", "4,500원")}, "12,320원"),
            ("basic", {"4350원 빵": ("4,350원", "8,700원"), "5000원 빵": ("5,000원", "5,000원")}, "13,700원"),
        ]:
            with self.subTest(등급=tier):
                buy(self.client, tier, [(4350, 2), (5000, 1)])  # Given: 할인율 10%일 때 한 주문
                with override_settings(MEMBER_DISCOUNT_RATES={"basic": 0, "gold": 15}):
                    page = self.client.get(f"/order/{Order.objects.latest('id').pk}/")  # When
                self.assertEqual(read_lines(page, "order-total"), (lines, total))  # Then


class MemberBannerFeatureTests(TestCase):
    def setUp(self):
        product = make_product("치즈 타르트", make_category(), price=5000)
        screen_prices(self.client, product.slug, tier="gold")
        self.pages = {
            "홈": "/", "목록": "/products/", "상세": f"/products/{product.slug}/", "장바구니": "/cart/",
            "주문 완료": f"/order/{Order.objects.latest('id').pk}/", "픽업 예약": "/reservations/new/",
        }

    def open_banner(self, tier, screen):
        """그 등급으로 화면을 열어 (응답 코드, 배너 글자)를 읽는다. 배너가 없으면 글자는 ""."""
        set_tier(self.client, tier)
        page = self.client.get(self.pages[screen])
        return page.status_code, _text(page.content.decode("utf-8"), "member-banner")

    # 기능: 헤더 배너의 할인율은 실제로 적용하는 할인율과 같다 (P4) · F-PRICING-004 · T-PRICING-004-FUNC-001
    def test_p4_banner_rate_is_the_applied_rate(self):
        for price, expected in [(5000, "4,500원")]:
            with self.subTest(정가=price):
                product = make_product("호두 깜빠뉴", make_category(), price=price)  # Given
                seen = screen_prices(self.client, product.slug, tier="gold")  # When
                self.assertEqual([seen["list"], seen["detail"], seen["order_unit"]], [expected] * 3)  # Then
                self.assertEqual(seen["banner"], BANNER)

    # 기능: 헤더 배너의 할인율은 실제로 적용하는 할인율과 같다 (P4) · F-PRICING-004 · T-PRICING-004-FUNC-002
    def test_p4_banner_on_every_page(self):
        for screen in self.pages:
            with self.subTest(화면=screen):
                # Given: setUp의 상품과 주문
                shown = self.open_banner("gold", screen)  # When
                self.assertEqual(shown, (200, BANNER))  # Then

    # 기능: 일반 등급에는 할인 배너가 보이지 않는다 (P6) · F-PRICING-009 · T-PRICING-009-FUNC-001
    def test_p6_no_banner_for_basic(self):
        for tier, screen, expected in [*(("basic", screen, "") for screen in self.pages), ("gold", "홈", BANNER)]:
            with self.subTest(등급=tier, 화면=screen):
                # Given: setUp의 상품과 주문
                shown = self.open_banner(tier, screen)  # When
                self.assertEqual(shown, (200, expected))  # Then
