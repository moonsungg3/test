"""문제 3 재현 테스트: 고치기 전에는 실패가 정상이고, 고친 뒤에 통과해야 한다. 번호는 harness/CONTRACT-3.md의 표와 같다.

정답은 업무 규칙(docs/rules-3.md)으로 정한 결과다. 지금 시각은 늘 2026-12-01(화) 14:00이다.
"""

from django.test import TestCase

from catalog.tests.factories import make_category, make_product
from reservations.models import DailyCapacity, Reservation
from reservations.tests.flow import frozen_now, make_pickup_store, reserve, saved_counts

NOW = "2026-12-01 14:00"
WALNUT = "walnut-campagne"

DONE = "예약 완료"
MSG_CLOSED = "선택한 날({}요일)은 {} 휴무일입니다."
MSG_HOURS = "픽업 시각은 08:00~19:30 사이여야 합니다."
MSG_LIMIT = "선택한 날의 예약 가능 수량을 넘었습니다(남은 수량 {}개)."


def shown(result):
    """접수는 확인 번호를 뺀 「예약 완료」로, 거절은 안내 문구 그대로."""
    return DONE if result["ok"] else result["message"]


def saved(count):
    """예약과 알림이 count건씩 저장된 상태."""
    return {"reservations": count, "notifications": count}


class PickupReservationProblemTests(TestCase):
    def setUp(self):
        self.walnut = make_product("호두 깜빠뉴", make_category("빵", "bread"), slug=WALNUT)
        self.main = make_pickup_store("본점", opens=8, closes=20, closed_weekday=0)
        self.gangnam = make_pickup_store("강남점", opens=8, closes=20, closed_weekday=6)
        self.pangyo = make_pickup_store("판교점", opens=8, closes=20, closed_weekday=1)

    # 기능: 휴무 요일에는 거절하고, 휴무가 아닌 요일에는 받는다 (C1) · F-PICKUP-008 · T-PICKUP-008-REG-001
    def test_c1_closed_weekday(self):
        rows = [
            (self.main, "2026-12-07", MSG_CLOSED.format("월", "본점"), 0),
            (self.main, "2026-12-06", DONE, 1),
            (self.gangnam, "2026-12-06", MSG_CLOSED.format("일", "강남점"), 0),
            (self.gangnam, "2026-12-05", DONE, 1),
        ]
        for store, date, expected, count in rows:
            with self.subTest(매장=store.name, 픽업=date), frozen_now(NOW):
                # Given
                Reservation.objects.all().delete()
                # When
                result = reserve(self.client, store, WALNUT, 2, date, "11:00")
                # Then
                self.assertEqual(shown(result), expected)
                self.assertEqual(saved_counts(), saved(count))

    # 기능: 휴무 요일에는 거절하고, 휴무가 아닌 요일에는 받는다 (C1) · F-PICKUP-008 · T-PICKUP-008-REG-002
    def test_c1_closed_message_priority(self):
        rows = [
            ("휴무 + 영업시간", self.main, "2026-12-07", "21:00", MSG_CLOSED.format("월", "본점")),
            ("영업시간만", self.main, "2026-12-06", "21:00", MSG_HOURS),
            ("휴무 + 2시간", self.pangyo, "2026-12-01", "15:30", MSG_CLOSED.format("화", "판교점")),
        ]
        for broken, store, date, time, expected in rows:
            with self.subTest(어긴_규칙=broken), frozen_now(NOW):
                # Given
                Reservation.objects.all().delete()
                # When
                result = reserve(self.client, store, WALNUT, 2, date, time)
                # Then
                self.assertEqual(shown(result), expected)
                self.assertEqual(saved_counts(), saved(0))

    # 기능: 하루 한도는 시각이 달라도 그날 합계로 센다 (C2) · F-PICKUP-009 · T-PICKUP-009-REG-001
    def test_c2_daily_total_across_times(self):
        DailyCapacity.objects.create(store=self.main, product=self.walnut, daily_limit=12)
        rows = [
            ([("11:00", 10)], "12:00", 3, MSG_LIMIT.format(2), 1),
            ([("11:00", 10)], "12:00", 2, DONE, 2),
            ([("11:00", 10)], "12:00", 10, MSG_LIMIT.format(2), 1),
            ([("08:00", 10)], "19:30", 3, MSG_LIMIT.format(2), 1),
            ([("11:00", 5), ("12:00", 4)], "13:00", 3, DONE, 3),
            ([("11:00", 5), ("12:00", 4)], "13:00", 4, MSG_LIMIT.format(3), 2),
        ]
        for earlier, time, quantity, expected, count in rows:
            with self.subTest(먼저=earlier, 시각=time, 수량=quantity), frozen_now(NOW):
                # Given
                Reservation.objects.all().delete()
                for earlier_time, amount in earlier:
                    reserve(self.client, self.main, WALNUT, amount, "2026-12-02", earlier_time)
                # When
                result = reserve(self.client, self.main, WALNUT, quantity, "2026-12-02", time)
                # Then
                self.assertEqual(shown(result), expected)
                self.assertEqual(saved_counts(), saved(count))
