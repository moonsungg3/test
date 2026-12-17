"""문제 1 회귀 테스트: 상품 목록을 고치기 전후에 그대로여야 하는 기능. 번호는 harness/CONTRACT-1.md의 표와 같다.

정답은 업무 규칙(docs/rules-1.md)으로 계산한 값이다. 지금 화면 값을 베끼지 않는다.
"""

import re

from django.test import TestCase

from catalog.models import Review, Stock
from catalog.tests.factories import make_category, make_product, make_store
from catalog.tests.pages import by_name, names, read_rows

# 평균이 반올림 경계에 놓이는 리뷰
REVIEWS_4_25 = [4, 4, 5, 4, (1, True)]  # 보이는 리뷰 17 ÷ 4 = 4.25 → 4.3 (숨김 1점은 뺀다)
REVIEWS_4_24 = [4] * 19 + [5] * 6  # 106 ÷ 25 = 4.24 → 4.2


class ProductListFeatureTests(TestCase):
    def setUp(self):
        self.cake = make_category("케이크", "cake", display_order=1)

    def rows(self, url="/products/"):
        return read_rows(self.client.get(url).content)

    def column(self, col):
        """{상품명: 그 칸의 글자}"""
        return {name: row[col] for name, row in by_name(self.rows()).items()}

    # 판매 중인 상품만 목록에 보인다
    def test_r1_only_active_products(self):
        for name in ["가 케이크", "나 케이크", "다 케이크"]:
            make_product(name, self.cake)
        make_product("판매 중지 케이크", self.cake, is_active=False)
        self.assertEqual(names(self.rows()), ["가 케이크", "나 케이크", "다 케이크"], "판매 중 3개만 보여야 한다")

    # 종류 순서대로, 같은 종류 안에서는 상품명 가나다순으로 나열한다
    def test_r2_category_order_then_name(self):
        bread = make_category("식빵", "bread", display_order=2)
        make_product("우유 식빵", bread)
        make_product("호두 롤", self.cake)
        make_product("녹차 롤", self.cake)
        self.assertEqual(names(self.rows()), ["녹차 롤", "호두 롤", "우유 식빵"], "종류 순서, 상품명 가나다순이어야 한다")

    # 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다
    def test_r3_three_ingredients_all_shown(self):
        make_product("재료 셋", self.cake, ingredients=["호두", "버터", "밀가루"])
        self.assertEqual(self.column("ingredients"), {"재료 셋": "밀가루, 버터, 호두"}, "3개면 모두 보여야 한다")

    # 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다
    def test_r3_four_ingredients_shortened(self):
        make_product("재료 넷", self.cake, ingredients=["호두", "버터", "밀가루", "설탕"])
        self.assertEqual(self.column("ingredients"), {"재료 넷": "밀가루, 버터, 설탕 외 1개"}, "4개면 외 1개여야 한다")

    # 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다
    def test_r3_each_product_keeps_its_own_ingredients(self):
        make_product("재료 다섯", self.cake, ingredients=["호두", "버터", "밀가루", "설탕", "달걀"])
        make_product("재료 둘", self.cake, ingredients=["호두", "소금"])
        self.assertEqual(
            self.column("ingredients"),
            {"재료 다섯": "달걀, 밀가루, 버터 외 2개", "재료 둘": "소금, 호두"},
            "상품마다 자기 재료만 보여야 한다",
        )

    # 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다
    def test_r4_zero_stock_is_soldout(self):
        make_product("재고 0", self.cake, stocks=[(make_store("본점"), 0)])
        self.assertEqual(self.column("stock"), {"재고 0": "품절"}, "영업 매장 재고 0개면 품절이어야 한다")

    # 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다
    def test_r4_one_stock_is_shown(self):
        make_product("재고 1", self.cake, stocks=[(make_store("본점"), 1)])
        self.assertEqual(self.column("stock"), {"재고 1": "1개"}, "영업 매장 재고 1개면 1개여야 한다")

    # 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다
    def test_r4_closed_store_is_not_counted(self):
        main, gangnam, closed = make_store("본점"), make_store("강남점"), make_store("수원점", is_open=False)
        make_product("영업 7", self.cake, stocks=[(main, 3), (gangnam, 4), (closed, 10)])
        make_product("휴업만 5", self.cake, stocks=[(main, 0), (closed, 5)])
        self.assertEqual(self.column("stock"), {"영업 7": "7개", "휴업만 5": "품절"}, "휴업 매장 재고는 빼야 한다")

    # 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다
    def test_r4_stock_is_not_multiplied_by_reviews(self):
        main, gangnam = make_store("본점"), make_store("강남점")
        make_product("리뷰 셋", self.cake, stocks=[(main, 3), (gangnam, 4)], reviews=[5, 4, 4])
        make_product("리뷰 없음", self.cake, stocks=[(main, 2)])
        self.assertEqual(self.column("stock"), {"리뷰 셋": "7개", "리뷰 없음": "2개"}, "리뷰 수가 재고에 영향을 주면 안 된다")

    # 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다
    def test_r5_average_rounds_half_up(self):
        make_product("평균 4.25", self.cake, reviews=REVIEWS_4_25)
        make_product("평균 4.24", self.cake, reviews=REVIEWS_4_24)
        self.assertEqual(
            self.column("rating"), {"평균 4.25": "4.3 (4)", "평균 4.24": "4.2 (25)"}, "4.25는 4.3, 4.24는 4.2여야 한다"
        )

    # 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다
    def test_r5_no_visible_review(self):
        make_product("리뷰 0개", self.cake)
        make_product("숨김만", self.cake, reviews=[(5, True)])
        self.assertEqual(
            self.column("rating"), {"리뷰 0개": "리뷰 없음", "숨김만": "리뷰 없음"}, "보이는 리뷰가 없으면 리뷰 없음이어야 한다"
        )

    # 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다
    def test_r5_one_visible_review(self):
        make_product("리뷰 1개", self.cake, reviews=[5])
        self.assertEqual(self.column("rating"), {"리뷰 1개": "5.0 (1)"}, "리뷰 1개면 5.0 (1)이어야 한다")

    # 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다
    def test_r5_review_count_is_not_multiplied_by_stores(self):
        main, gangnam = make_store("본점"), make_store("강남점")
        make_product("매장 둘", self.cake, stocks=[(main, 3), (gangnam, 4)], reviews=[4, 5])
        self.assertEqual(self.column("rating"), {"매장 둘": "4.5 (2)"}, "매장 수가 리뷰 수에 영향을 주면 안 된다")

    # 상품명을 누르면 그 상품의 상세 화면으로 간다
    def test_r6_name_links_to_detail(self):
        make_product("녹차 롤", self.cake, slug="cake-001")
        href = self.rows()[0]["href"]
        self.assertEqual(href, "/products/cake-001/", "상품명 링크는 그 상품의 상세 주소여야 한다")
        self.assertContains(self.client.get(href), '<h1 id="product-name">녹차 롤</h1>', html=True)

    # 재고 · 리뷰를 바꾸면 다음 요청에 바로 보인다
    def test_r7_stock_change_is_visible_next_request(self):
        main, gangnam = make_store("본점"), make_store("강남점")
        product = make_product("녹차 롤", self.cake, stocks=[(main, 3), (gangnam, 4)])
        self.assertEqual(self.column("stock"), {"녹차 롤": "7개"}, "바꾸기 전 재고는 7개여야 한다")
        Stock.objects.filter(product=product, store=main).update(quantity=8)
        self.assertEqual(self.column("stock"), {"녹차 롤": "12개"}, "재고를 바꾸면 바로 12개여야 한다")

    # 재고 · 리뷰를 바꾸면 다음 요청에 바로 보인다
    def test_r7_review_change_is_visible_next_request(self):
        product = make_product("녹차 롤", self.cake, reviews=[4])
        self.assertEqual(self.column("rating"), {"녹차 롤": "4.0 (1)"}, "바꾸기 전 별점은 4.0 (1)이어야 한다")
        added = Review.objects.create(product=product, rating=5)
        self.assertEqual(self.column("rating"), {"녹차 롤": "4.5 (2)"}, "리뷰를 더하면 바로 4.5 (2)여야 한다")
        Review.objects.filter(pk=added.pk).update(is_hidden=True)
        self.assertEqual(self.column("rating"), {"녹차 롤": "4.0 (1)"}, "리뷰를 숨기면 바로 4.0 (1)이어야 한다")

    # 종류를 고르면 그 종류의 판매 중인 상품만 보인다
    def test_r9_category_filter(self):
        bread = make_category("식빵", "bread", display_order=2)
        make_product("호두 롤", self.cake)
        make_product("녹차 롤", self.cake)
        make_product("판매 중지 롤", self.cake, is_active=False)
        make_product("우유 식빵", bread)
        self.assertEqual(names(self.rows("/products/?category=cake")), ["녹차 롤", "호두 롤"], "케이크만 보여야 한다")
        self.assertEqual(names(self.rows("/products/?category=bread")), ["우유 식빵"], "식빵만 보여야 한다")

    # 목록의 종류 칸에 그 상품의 종류 이름이 보인다
    def test_r10_category_name(self):
        bread = make_category("식빵", "bread", display_order=2)
        make_product("녹차 롤", self.cake)
        make_product("우유 식빵", bread)
        self.assertEqual(self.column("category"), {"녹차 롤": "케이크", "우유 식빵": "식빵"}, "상품마다 자기 종류여야 한다")


class ProductDetailRatingTests(TestCase):
    def setUp(self):
        self.cake = make_category("케이크", "cake", display_order=1)

    def rating(self, product):
        """상품 상세의 「리뷰」 제목 옆에 보이는 별점 글자."""
        html = self.client.get(f"/products/{product.slug}/").content.decode("utf-8")
        heading = next(h for h in re.findall(r"<h2[^>]*>(.*?)</h2>", html, re.S) if h.strip().startswith("리뷰"))
        return " ".join(re.sub(r"<[^>]+>", " ", heading).split()).removeprefix("리뷰").strip()

    # 상품 상세의 리뷰 제목 옆에도 같은 규칙의 별점과 리뷰 수가 보인다
    def test_r8_detail_average_rounds_half_up(self):
        over = make_product("평균 4.25", self.cake, reviews=REVIEWS_4_25)
        under = make_product("평균 4.24", self.cake, reviews=REVIEWS_4_24)
        self.assertEqual([self.rating(over), self.rating(under)], ["4.3 (4)", "4.2 (25)"], "상세도 4.25는 4.3, 4.24는 4.2여야 한다")

    # 상품 상세의 리뷰 제목 옆에도 같은 규칙의 별점과 리뷰 수가 보인다
    def test_r8_detail_no_visible_review(self):
        empty = make_product("리뷰 0개", self.cake)
        hidden = make_product("숨김만", self.cake, reviews=[(5, True)])
        self.assertEqual([self.rating(empty), self.rating(hidden)], ["리뷰 없음", "리뷰 없음"], "상세도 리뷰 없음이어야 한다")

    # 상품 상세의 리뷰 제목 옆에도 같은 규칙의 별점과 리뷰 수가 보인다
    def test_r8_detail_one_visible_review(self):
        product = make_product("리뷰 1개", self.cake, reviews=[5])
        self.assertEqual(self.rating(product), "5.0 (1)", "상세도 리뷰 1개면 5.0 (1)이어야 한다")
