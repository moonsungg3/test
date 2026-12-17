"""문제 3 회귀 테스트: 픽업 예약을 고치기 전후에 그대로여야 하는 기능. 번호는 harness/CONTRACT-3.md의 표와 같다.

정답은 업무 규칙(docs/rules-3.md)으로 정한 결과다. 지금 화면 값을 베끼지 않는다.
지금 시각은 늘 2026-12-01(화) 14:00이다. 휴무 요일과 시각이 다른 같은 날 합계는 재현 테스트(test_3_problem.py)가 맡는다.
"""

import re

from django.test import TestCase
from django.utils.html import strip_tags

from catalog.tests.factories import make_category, make_product
from reservations.models import DailyCapacity, Reservation
from reservations.tests.flow import at, frozen_now, make_pickup_store, reserve, saved_counts

NOW = "2026-12-01 14:00"
WALNUT, SALT = "walnut-campagne", "salt-bread"

DONE = "예약 완료"
MSG_QUANTITY = "한 번에 1~10개까지 예약할 수 있습니다."
MSG_DATE = "픽업은 오늘부터 7일 이내로만 예약할 수 있습니다."
MSG_HOURS = "픽업 시각은 08:00~19:30 사이여야 합니다."
MSG_LEAD = "픽업은 지금부터 2시간 뒤부터 예약할 수 있습니다."
MSG_LIMIT = "선택한 날의 예약 가능 수량을 넘었습니다(남은 수량 {}개)."


def shown(result):
    """접수는 확인 번호를 뺀 「예약 완료」로, 거절은 안내 문구 그대로."""
    return DONE if result["ok"] else result["message"]


def saved(count):
    """예약과 알림이 count건씩 저장된 상태."""
    return {"reservations": count, "notifications": count}


def status_rows(html):
    """「예약 현황」 표의 행 목록: (픽업 날짜, 매장, 상품, 예약 합계, 하루 한도, 상태)"""
    table = html.decode("utf-8").split('id="reservation-status"')[1]
    cells = [strip_tags(cell).strip() for cell in re.findall(r"<td[^>]*data-col=[^>]*>(.*?)</td>", table, flags=re.S)]
    return list(zip(*[iter(cells)] * 6))


class PickupReservationFeatureTests(TestCase):
    def setUp(self):
        bread = make_category("빵", "bread")
        self.walnut = make_product("호두 깜빠뉴", bread, slug=WALNUT)
        self.salt = make_product("소금빵", bread, slug=SALT)
        self.main = make_pickup_store("본점", opens=8, closes=20, closed_weekday=0)
        self.gangnam = make_pickup_store("강남점", opens=8, closes=20, closed_weekday=6)

    # 기능: 규칙을 모두 지킨 예약은 받고, 예약 1건과 매장 알림 1건을 저장한다 (OK) · F-PICKUP-001 · T-PICKUP-001-FUNC-001
    def test_ok_reservation_and_notification_saved(self):
        for date in ["2026-12-02", "2026-12-03", "2026-12-04", "2026-12-05", "2026-12-08"]:
            with self.subTest(픽업=date), frozen_now(NOW):
                # Given
                Reservation.objects.all().delete()
                # When
                result = reserve(self.client, self.main, WALNUT, 2, date, "11:00")
                # Then
                self.assertRegex(result["message"], r"^예약 완료: 확인 번호 P\d{5}$")
                self.assertEqual(saved_counts(), saved(1))

    # 기능: 픽업 시각은 영업시간 안, 마감 30분 전까지만 받는다 (RP2) · F-PICKUP-002 · T-PICKUP-002-FUNC-001
    def test_rp2_opening_hours(self):
        rows = [("19:30", DONE, 1), ("19:31", MSG_HOURS, 0), ("08:00", DONE, 1), ("07:59", MSG_HOURS, 0), ("19:45", MSG_HOURS, 0)]
        for time, expected, count in rows:
            with self.subTest(시각=time), frozen_now(NOW):
                # Given
                Reservation.objects.all().delete()
                # When
                result = reserve(self.client, self.main, WALNUT, 2, "2026-12-02", time)
                # Then
                self.assertEqual(shown(result), expected)
                self.assertEqual(saved_counts(), saved(count))

    # 기능: 픽업은 지금부터 2시간 뒤부터 받는다 (RP3) · F-PICKUP-003 · T-PICKUP-003-FUNC-001
    def test_rp3_two_hours_ahead(self):
        for time, expected, count in [("16:00", DONE, 1), ("15:59", MSG_LEAD, 0), ("15:30", MSG_LEAD, 0)]:
            with self.subTest(오늘=time), frozen_now(NOW):
                # Given
                Reservation.objects.all().delete()
                # When
                result = reserve(self.client, self.main, WALNUT, 2, "2026-12-01", time)
                # Then
                self.assertEqual(shown(result), expected)
                self.assertEqual(saved_counts(), saved(count))

    # 기능: 픽업 날짜는 오늘부터 7일 이내만 받는다 (RP4) · F-PICKUP-004 · T-PICKUP-004-FUNC-001
    def test_rp4_within_seven_days(self):
        rows = [
            ("2026-12-01", "16:00", DONE, 1),
            ("2026-11-30", "16:00", MSG_DATE, 0),
            ("2026-12-08", "11:00", DONE, 1),
            ("2026-12-09", "11:00", MSG_DATE, 0),
        ]
        for date, time, expected, count in rows:
            with self.subTest(픽업=date), frozen_now(NOW):
                # Given
                Reservation.objects.all().delete()
                # When
                result = reserve(self.client, self.main, WALNUT, 2, date, time)
                # Then
                self.assertEqual(shown(result), expected)
                self.assertEqual(saved_counts(), saved(count))

    # 기능: 한 번에 1~10개만 받는다 (RP5) · F-PICKUP-005 · T-PICKUP-005-FUNC-001
    def test_rp5_one_to_ten(self):
        for quantity, expected, count in [(1, DONE, 1), (0, MSG_QUANTITY, 0), (10, DONE, 1), (11, MSG_QUANTITY, 0)]:
            with self.subTest(수량=quantity), frozen_now(NOW):
                # Given
                Reservation.objects.all().delete()
                # When
                result = reserve(self.client, self.main, WALNUT, quantity, "2026-12-02", "11:00")
                # Then
                self.assertEqual(shown(result), expected)
                self.assertEqual(saved_counts(), saved(count))

    # 기능: 같은 시각에 몰린 예약이 하루 한도를 넘으면 남은 수량을 안내하고 거절한다 (RP6) · F-PICKUP-006 · T-PICKUP-006-FUNC-001
    def test_rp6_same_time_over_limit(self):
        DailyCapacity.objects.create(store=self.main, product=self.walnut, daily_limit=12)
        rows = [
            ([10], 2, DONE, 2),
            ([10], 3, MSG_LIMIT.format(2), 1),
            ([5, 4], 3, DONE, 3),
            ([5, 4], 4, MSG_LIMIT.format(3), 2),
            ([10, 2], 1, MSG_LIMIT.format(0), 2),
        ]
        for earlier, quantity, expected, count in rows:
            with self.subTest(먼저=earlier, 수량=quantity), frozen_now(NOW):
                # Given
                Reservation.objects.all().delete()
                for amount in earlier:
                    reserve(self.client, self.main, WALNUT, amount, "2026-12-02", "11:00")
                # When
                result = reserve(self.client, self.main, WALNUT, quantity, "2026-12-02", "11:00")
                # Then
                self.assertEqual(shown(result), expected)
                self.assertEqual(saved_counts(), saved(count))

    # 기능: 여러 규칙을 함께 어기면 우선순위가 가장 높은 안내 하나만 보인다 (PRIO) · F-PICKUP-007 · T-PICKUP-007-FUNC-001
    def test_prio_highest_message_only(self):
        DailyCapacity.objects.create(store=self.main, product=self.walnut, daily_limit=12)
        rows = [
            ("수량 + 날짜", 11, "2026-12-09", "11:00", MSG_QUANTITY),
            ("수량 + 휴무", 11, "2026-12-07", "11:00", MSG_QUANTITY),
            ("수량 + 영업시간", 11, "2026-12-02", "21:00", MSG_QUANTITY),
            ("수량 + 한도", 11, "2026-12-02", "11:00", MSG_QUANTITY),
            ("날짜 + 휴무", 2, "2026-12-14", "11:00", MSG_DATE),
            ("날짜 + 영업시간", 2, "2026-12-09", "21:00", MSG_DATE),
            ("영업시간 + 2시간", 2, "2026-12-01", "07:59", MSG_HOURS),
            ("영업시간 + 한도", 3, "2026-12-02", "19:45", MSG_HOURS),
            ("2시간 + 한도", 3, "2026-12-01", "15:30", MSG_LEAD),
        ]
        for broken, quantity, date, time, expected in rows:
            with self.subTest(어긴_규칙=broken), frozen_now(NOW):
                # Given
                Reservation.objects.all().delete()
                reserve(self.client, self.main, WALNUT, 10, "2026-12-01", "16:00")
                reserve(self.client, self.main, WALNUT, 10, "2026-12-02", "11:00")
                # When
                result = reserve(self.client, self.main, WALNUT, quantity, date, time)
                # Then
                self.assertEqual(shown(result), expected)
                self.assertEqual(saved_counts(), saved(2))

    # 기능: 하루 한도는 매장 · 상품 · 날짜마다 따로 세고, 한도를 정하지 않은 상품은 20개까지 받는다 (RP7) · F-PICKUP-010 · T-PICKUP-010-FUNC-001
    def test_rp7_limit_per_store_product_date(self):
        DailyCapacity.objects.create(store=self.main, product=self.walnut, daily_limit=12)
        DailyCapacity.objects.create(store=self.gangnam, product=self.walnut, daily_limit=15)
        main_10 = (self.main, WALNUT, 10, "2026-12-02", "11:00")
        main_2 = (self.main, WALNUT, 2, "2026-12-02", "11:00")
        gangnam_10 = (self.gangnam, WALNUT, 10, "2026-12-02", "11:00")
        rows = [
            ("다른 매장", [main_10], gangnam_10, DONE, 2),
            ("강남점 한도까지", [gangnam_10], (self.gangnam, WALNUT, 5, "2026-12-02", "11:00"), DONE, 2),
            ("강남점 한도 초과", [gangnam_10], (self.gangnam, WALNUT, 6, "2026-12-02", "11:00"), MSG_LIMIT.format(5), 1),
            ("다른 상품", [main_10, main_2], (self.main, SALT, 10, "2026-12-02", "11:00"), DONE, 3),
            ("다른 날", [(self.main, WALNUT, 10, "2026-12-03", "11:00")], main_10, DONE, 2),
            ("서울 날짜로 다른 날", [(self.main, WALNUT, 10, "2026-12-03", "08:00")], (self.main, WALNUT, 10, "2026-12-02", "12:00"), DONE, 2),
        ]
        for case, earlier, request, expected, count in rows:
            with self.subTest(경우=case), frozen_now(NOW):
                # Given
                Reservation.objects.all().delete()
                for earlier_request in earlier:
                    reserve(self.client, *earlier_request)
                # When
                result = reserve(self.client, *request)
                # Then
                self.assertEqual(shown(result), expected)
                self.assertEqual(saved_counts(), saved(count))

    # 기능: 하루 한도는 매장 · 상품 · 날짜마다 따로 세고, 한도를 정하지 않은 상품은 20개까지 받는다 (RP7) · F-PICKUP-010 · T-PICKUP-010-FUNC-002
    def test_rp7_default_limit_twenty(self):
        rows = [([10], 10, DONE, 2), ([10, 1], 10, MSG_LIMIT.format(9), 2), ([10, 10], 1, MSG_LIMIT.format(0), 2)]
        for earlier, quantity, expected, count in rows:
            with self.subTest(먼저=earlier, 수량=quantity), frozen_now(NOW):
                # Given
                Reservation.objects.all().delete()
                for amount in earlier:
                    reserve(self.client, self.main, SALT, amount, "2026-12-02", "11:00")
                # When
                result = reserve(self.client, self.main, SALT, quantity, "2026-12-02", "11:00")
                # Then
                self.assertEqual(shown(result), expected)
                self.assertEqual(saved_counts(), saved(count))

    # 기능: 「예약 현황」 표에 픽업 날짜 · 매장 · 상품별 예약 합계와 하루 한도, 상태가 보인다 (RP8) · F-PICKUP-011 · T-PICKUP-011-FUNC-001
    def test_rp8_status_table_totals(self):
        DailyCapacity.objects.create(store=self.main, product=self.walnut, daily_limit=12)
        main, gangnam = "본점 (08:00~20:00, 월요일 휴무)", "강남점 (08:00~20:00, 일요일 휴무)"
        rows = [
            (
                "하루의 양 끝",
                [(self.main, self.walnut, 10, "2026-12-02 08:00"), (self.main, self.walnut, 2, "2026-12-02 19:30")],
                [("12-02(수)", main, "호두 깜빠뉴", "12개", "12개", "정상")],
            ),
            (
                "한도를 넘긴 예약이 남아 있음",
                [(self.main, self.walnut, 10, "2026-12-02 11:00"), (self.main, self.walnut, 3, "2026-12-02 12:00")],
                [("12-02(수)", main, "호두 깜빠뉴", "13개", "12개", "한도 초과")],
            ),
            (
                "다른 날",
                [(self.main, self.walnut, 4, "2026-12-02 11:00"), (self.main, self.walnut, 3, "2026-12-03 08:00")],
                [
                    ("12-02(수)", main, "호두 깜빠뉴", "4개", "12개", "정상"),
                    ("12-03(목)", main, "호두 깜빠뉴", "3개", "12개", "정상"),
                ],
            ),
            (
                "다른 매장 · 다른 상품",
                [
                    (self.main, self.walnut, 4, "2026-12-02 11:00"),
                    (self.gangnam, self.walnut, 5, "2026-12-02 11:00"),
                    (self.main, self.salt, 6, "2026-12-02 11:00"),
                ],
                [
                    ("12-02(수)", main, "호두 깜빠뉴", "4개", "12개", "정상"),
                    ("12-02(수)", gangnam, "호두 깜빠뉴", "5개", "20개", "정상"),
                    ("12-02(수)", main, "소금빵", "6개", "20개", "정상"),
                ],
            ),
        ]
        for case, reservations, expected in rows:
            with self.subTest(경우=case), frozen_now(NOW):
                # Given — 한도를 넘긴 예약은 화면으로 만들 수 없어 직접 저장한다
                Reservation.objects.all().delete()
                for store, product, quantity, pickup in reservations:
                    Reservation.objects.create(store=store, product=product, quantity=quantity, pickup_at=at(pickup), created_at=at(NOW))
                # When
                response = self.client.get("/reservations/new/")
                # Then
                self.assertCountEqual(status_rows(response.content), expected)

    # 기능: 「예약 현황」 표에 픽업 날짜 · 매장 · 상품별 예약 합계와 하루 한도, 상태가 보인다 (RP8) · F-PICKUP-011 · T-PICKUP-011-FUNC-002
    def test_rp8_status_after_reservation(self):
        DailyCapacity.objects.create(store=self.main, product=self.walnut, daily_limit=12)
        for quantity, total in [(2, "12개"), (3, "10개")]:
            with self.subTest(수량=quantity), frozen_now(NOW):
                # Given
                Reservation.objects.all().delete()
                reserve(self.client, self.main, WALNUT, 10, "2026-12-02", "11:00")
                # When — reserve는 결과 문구만 돌려주므로, 결과 화면의 표를 읽으려고 직접 보낸다
                form = {"store": self.main.pk, "product": WALNUT, "quantity": quantity, "pickup_date": "2026-12-02", "pickup_time": "11:00"}
                result_page = self.client.post("/reservations/new/", form)
                reopened_page = self.client.get("/reservations/new/")
                # Then
                expected = [("12-02(수)", "본점 (08:00~20:00, 월요일 휴무)", "호두 깜빠뉴", total, "12개", "정상")]
                self.assertEqual(status_rows(result_page.content), expected)
                self.assertEqual(status_rows(reopened_page.content), expected)
