"""문제 2 재현 테스트: 고치기 전에는 실패가 정상이고, 고친 뒤에 통과해야 한다. 번호는 harness/CONTRACT-2.md의 표와 같다."""

from django.test import TestCase, override_settings

from catalog.tests.factories import make_category, make_product
from catalog.tests.pricing_flow import screen_prices
from catalog.tests.test_2_features import buy
from harness.problems.p2_member_price import describe_follow, follow_report, source_report


class MemberPriceProblemTests(TestCase):
    # 기능: 장바구니 단가도 상세 화면의 회원가와 같다 (C1) · F-PRICING-005 · T-PRICING-005-REG-001
    def test_c1_cart_unit_price_equals_detail(self):
        for price, unit, total in [
            (4350, "3,910원", "7,820원"), (5000, "4,500원", "9,000원"), (2990, "2,690원", "5,380원"),
            (4344, "3,900원", "7,800원"), (4345, "3,910원", "7,820원"),
        ]:
            with self.subTest(정가=price):
                product = make_product("호두 깜빠뉴", make_category(), price=price)  # Given
                seen = screen_prices(self.client, product.slug, quantity=2, tier="gold")  # When
                self.assertEqual([seen["detail"], seen["cart_unit"]], [unit] * 2, "상세 회원가와 장바구니 단가")  # Then
                self.assertEqual([seen["order_total"], seen["cart_total"]], [total] * 2, "주문 금액과 장바구니 합계")

    # 기능: 장바구니 단가도 상세 화면의 회원가와 같다 (C1) · F-PRICING-005 · T-PRICING-005-REG-002
    def test_c1_cart_with_two_products_equals_order(self):
        # Given: 값이 다른 두 상품을 골드 등급으로 담는다
        lines = {"4350원 빵": ("3,910원", "7,820원"), "5000원 빵": ("4,500원", "4,500원")}
        cart, order = buy(self.client, "gold", [(4350, 2), (5000, 1)])  # When
        self.assertEqual(cart, (lines, "12,320원"), "장바구니의 줄 금액과 합계")  # Then
        self.assertEqual(order, cart, "주문 금액과 장바구니 합계")

    # 기능: 할인율 설정만 바꾸면 다섯 화면이 모두 따라간다 (G1) · F-PRICING-006 · T-PRICING-006-REG-001
    @override_settings(MEMBER_DISCOUNT_RATES={"basic": 0, "gold": 15})
    def test_g1_all_screens_follow_the_setting(self):
        product = make_product("호두 깜빠뉴", make_category(), price=4350)  # Given
        report = follow_report(screen_prices(self.client, product.slug, quantity=2, tier="gold"))  # When
        self.assertTrue(all(ok for ok, _ in report.values()), describe_follow(report))  # Then

    # 기능: 할인율은 설정 한 곳에서만 읽고, 화면 코드에 숫자를 적지 않는다 (G2) · F-PRICING-007 · T-PRICING-007-REG-001
    def test_g2_rate_is_read_in_one_place(self):
        # Given: 지금 앱 코드
        found = source_report()  # When
        self.assertEqual(len(found["setting_reads"]), 1, f"설정 참조는 1곳이어야 한다 {found['setting_reads']}")  # Then
        self.assertEqual(found["literals"], [], "하드코딩은 0곳이어야 한다")
