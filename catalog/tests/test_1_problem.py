"""문제 1 재현 테스트: 고치기 전에는 실패가 정상이고, 고친 뒤에 통과해야 한다. 번호는 harness/CONTRACT-1.md의 표와 같다."""

from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext

from catalog.tests.factories import make_category, make_products, make_store

MAX_QUERIES = 8


class ProductListQueryTests(TestCase):
    def count_queries(self, expected_rows):
        with CaptureQueriesContext(connection) as captured:
            response = self.client.get("/products/")
        self.assertEqual(response.content.count(b"data-product="), expected_rows, "목록에 모든 상품이 보여야 한다")
        return len(captured)

    # 목록을 여는 쿼리 수가 상품 수와 무관하다
    def test_g1_query_count_does_not_grow(self):
        category = make_category("케이크", "cake")
        stores = [make_store("본점"), make_store("강남점"), make_store("수원점", is_open=False)]
        make_products(5, category, stores)
        few = self.count_queries(5)
        make_products(20, category, stores)
        many = self.count_queries(25)
        message = f"상품 5개 → 쿼리 {few}개, 상품 25개 → 쿼리 {many}개({many - few}개 증가)"
        self.assertEqual(many, few, message)
        self.assertLessEqual(many, MAX_QUERIES, f"{message}, {MAX_QUERIES}개 이하여야 한다")
