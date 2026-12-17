# 기능 · 코드 · 테스트 매핑

파일을 고쳤을 때 어느 기능의 테스트를 먼저 돌릴지 찾는 표다. 쓰고 유지하는 규칙은 `CLAUDE.md` 「공통 규칙」, ID 규칙은 「기능 ID와 테스트 ID」에 있다.

- 찾는 법: 바뀐 파일을 먼저 「공용 코드」에서 찾는다. 있으면 전부 돌린다. 없으면 「코드」 칸에서 찾아 그 행의 테스트만 먼저 돌린다. 어디에도 없으면 전부 돌린다.
- 쓰는 법: 기능은 「문제 N」 절마다 한 행이다. 테스트가 여러 개면 `<br>`로 잇는다. 「(공용)」은 「공용 코드」 표에 있는 파일이다.
- 문제 2 · 3의 행은 원인 분석 뒤에 메인 대화가 적는다. 테스트를 만들기 전에는 테스트 칸을 비워 둔다.

## 문제 1

| 기능 ID | 기능 | 코드(파일:함수) | 테스트(ID → 이름) | 검증 기준 번호 |
|---|---|---|---|---|
| F-CATALOG-001 | 판매 중인 상품만 목록에 보인다 | catalog/views.py:product_list · templates/catalog/product_list.html | T-CATALOG-001-FUNC-001 → test_r1_only_active_products | R1 |
| F-CATALOG-002 | 종류 순서대로, 같은 종류 안에서는 상품명 가나다순으로 나열한다 | catalog/views.py:product_list · templates/catalog/product_list.html | T-CATALOG-002-FUNC-001 → test_r2_category_order_then_name | R2 |
| F-CATALOG-003 | 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다 | catalog/views.py:product_list · catalog/models.py:Product.ingredient_names(공용) · templates/catalog/product_list.html | T-CATALOG-003-FUNC-001 → test_r3_three_ingredients_all_shown<br>T-CATALOG-003-FUNC-002 → test_r3_four_ingredients_shortened<br>T-CATALOG-003-FUNC-003 → test_r3_each_product_keeps_its_own_ingredients | R3 |
| F-CATALOG-004 | 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다 | catalog/views.py:product_list · catalog/models.py:Product.stock_total(공용) · templates/catalog/product_list.html | T-CATALOG-004-FUNC-001 → test_r4_zero_stock_is_soldout<br>T-CATALOG-004-FUNC-002 → test_r4_one_stock_is_shown<br>T-CATALOG-004-FUNC-003 → test_r4_closed_store_is_not_counted<br>T-CATALOG-004-FUNC-004 → test_r4_stock_is_not_multiplied_by_reviews | R4 |
| F-CATALOG-005 | 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다 | catalog/views.py:product_list · catalog/models.py:Product.rating_summary(공용) · templates/catalog/product_list.html | T-CATALOG-005-FUNC-001 → test_r5_average_rounds_half_up<br>T-CATALOG-005-FUNC-002 → test_r5_no_visible_review<br>T-CATALOG-005-FUNC-003 → test_r5_one_visible_review<br>T-CATALOG-005-FUNC-004 → test_r5_review_count_is_not_multiplied_by_stores | R5 |
| F-CATALOG-006 | 상품명을 누르면 그 상품의 상세 화면으로 간다 | catalog/views.py:product_list · templates/catalog/product_list.html · catalog/urls.py(공용) · catalog/shop_views.py:product_detail · templates/catalog/product_detail.html | T-CATALOG-006-FUNC-001 → test_r6_name_links_to_detail | R6 |
| F-CATALOG-007 | 재고 · 리뷰를 바꾸면 다음 요청에 바로 보인다 | catalog/views.py:product_list · catalog/models.py:Product.stock_total(공용) · catalog/models.py:Product.rating_summary(공용) · templates/catalog/product_list.html | T-CATALOG-007-FUNC-001 → test_r7_stock_change_is_visible_next_request<br>T-CATALOG-007-FUNC-002 → test_r7_review_change_is_visible_next_request | R7 |
| F-CATALOG-008 | 상품 상세의 리뷰 제목 옆에도 같은 규칙의 별점과 리뷰 수가 보인다 | catalog/shop_views.py:product_detail · catalog/models.py:Product.rating_summary(공용) · templates/catalog/product_detail.html | T-CATALOG-008-FUNC-001 → test_r8_detail_average_rounds_half_up<br>T-CATALOG-008-FUNC-002 → test_r8_detail_no_visible_review<br>T-CATALOG-008-FUNC-003 → test_r8_detail_one_visible_review | R8 |
| F-CATALOG-009 | 종류를 고르면 그 종류의 판매 중인 상품만 보인다 | catalog/views.py:product_list · templates/catalog/product_list.html | T-CATALOG-009-FUNC-001 → test_r9_category_filter | R9 |
| F-CATALOG-010 | 목록의 종류 칸에 그 상품의 종류 이름이 보인다 | catalog/views.py:product_list · templates/catalog/product_list.html | T-CATALOG-010-FUNC-001 → test_r10_category_name | R10 |
| F-CATALOG-011 | 목록을 여는 쿼리 수가 상품 수와 무관하다 | catalog/views.py:product_list · catalog/views.py:category_nav · catalog/models.py:Product.ingredient_names(공용) · catalog/models.py:Product.stock_total(공용) · catalog/models.py:Product.rating_summary(공용) · templates/catalog/product_list.html | T-CATALOG-011-REG-001 → test_g1_query_count_does_not_grow | G1 |

## 문제 2

| 기능 ID | 기능 | 코드(파일:함수) | 테스트(ID → 이름) | 검증 기준 번호 |
|---|---|---|---|---|
| F-PRICING-001 | 일반 등급에는 모든 화면에서 정가가 보인다 | catalog/views.py:product_list · catalog/templatetags/member.py:member_price(공용) · catalog/templatetags/member.py:discount_rate(공용) · bakery/settings.py:MEMBER_DISCOUNT_RATES(공용) · templates/catalog/product_list.html · catalog/shop_views.py:product_detail · templates/catalog/product_detail.html · catalog/shop_views.py:cart_view · templates/catalog/cart.html · catalog/shop_views.py:order_create · catalog/shop_views.py:order_complete · templates/catalog/order_complete.html · catalog/context_processors.py:member(공용) | T-PRICING-001-FUNC-001 → test_p1_basic_sees_list_price | P1 |
| F-PRICING-002 | 골드 회원가는 정가에서 할인율만큼 깎고 10원 미만을 버린 값이다 | catalog/views.py:product_list · catalog/templatetags/member.py:member_price(공용) · catalog/templatetags/member.py:discount_rate(공용) · templates/catalog/product_list.html · catalog/shop_views.py:product_detail · templates/catalog/product_detail.html · catalog/shop_views.py:order_create · catalog/shop_views.py:order_complete · templates/catalog/order_complete.html · catalog/context_processors.py:member(공용) · bakery/settings.py:MEMBER_DISCOUNT_RATES(공용) | T-PRICING-002-FUNC-001 → test_p2_gold_member_price | P2 |
| F-PRICING-003 | 줄 금액은 단가 × 수량이고, 합계는 줄 금액을 더한 값이다 | catalog/templatetags/member.py:member_price(공용) · catalog/templatetags/member.py:discount_rate(공용) · bakery/settings.py:MEMBER_DISCOUNT_RATES(공용) · catalog/shop_views.py:cart_view · templates/catalog/cart.html · catalog/shop_views.py:order_create · catalog/shop_views.py:order_complete · templates/catalog/order_complete.html | T-PRICING-003-FUNC-001 → test_p3_basic_cart_and_order_totals<br>T-PRICING-003-FUNC-002 → test_p3_gold_order_totals | P3 |
| F-PRICING-004 | 헤더 배너의 할인율은 실제로 적용하는 할인율과 같다 | catalog/templatetags/member.py:discount_rate(공용) · templates/partials/header_extra.html(공용) · templates/base.html(공용) · catalog/context_processors.py:member(공용) · bakery/settings.py:MEMBER_DISCOUNT_RATES(공용) | T-PRICING-004-FUNC-001 → test_p4_banner_rate_is_the_applied_rate<br>T-PRICING-004-FUNC-002 → test_p4_banner_on_every_page | P4 |
| F-PRICING-005 | 장바구니 단가도 상세 화면의 회원가와 같다 | catalog/templatetags/member.py:member_price(공용) · catalog/templatetags/member.py:discount_rate(공용) · catalog/shop_views.py:cart_view · templates/catalog/cart.html · catalog/shop_views.py:product_detail · templates/catalog/product_detail.html · catalog/shop_views.py:order_create · catalog/shop_views.py:order_complete · templates/catalog/order_complete.html · bakery/settings.py:MEMBER_DISCOUNT_RATES(공용) | T-PRICING-005-REG-001 → test_c1_cart_unit_price_equals_detail<br>T-PRICING-005-REG-002 → test_c1_cart_with_two_products_equals_order | C1 |
| F-PRICING-006 | 할인율 설정만 바꾸면 다섯 화면이 모두 따라간다 | bakery/settings.py:MEMBER_DISCOUNT_RATES(공용) · catalog/views.py:product_list · catalog/templatetags/member.py:member_price(공용) · catalog/templatetags/member.py:discount_rate(공용) · templates/catalog/product_list.html · catalog/shop_views.py:product_detail · templates/catalog/product_detail.html · catalog/shop_views.py:cart_view · templates/catalog/cart.html · catalog/shop_views.py:order_create · catalog/shop_views.py:order_complete · templates/catalog/order_complete.html · templates/partials/header_extra.html(공용) | T-PRICING-006-REG-001 → test_g1_all_screens_follow_the_setting | G1 |
| F-PRICING-007 | 할인율은 설정 한 곳에서만 읽고, 화면 코드에 숫자를 적지 않는다 | bakery/settings.py:MEMBER_DISCOUNT_RATES(공용) · catalog/templatetags/member.py:member_price(공용) · catalog/templatetags/member.py:discount_rate(공용) · catalog/shop_views.py:product_detail · catalog/shop_views.py:cart_view · catalog/shop_views.py:order_create · templates/partials/header_extra.html(공용) | T-PRICING-007-REG-001 → test_g2_rate_is_read_in_one_place | G2 |
| F-PRICING-008 | 이미 한 주문의 금액은 할인율을 바꾼 뒤에도 주문할 때의 금액 그대로 보인다 | catalog/templatetags/member.py:member_price(공용) · catalog/templatetags/member.py:discount_rate(공용) · bakery/settings.py:MEMBER_DISCOUNT_RATES(공용) · catalog/shop_views.py:order_create · catalog/shop_views.py:order_complete · catalog/models.py:Order(공용) · catalog/models.py:OrderLine(공용) · templates/catalog/order_complete.html | T-PRICING-008-FUNC-001 → test_p5_past_order_keeps_its_amount | P5 |
| F-PRICING-009 | 일반 등급에는 할인 배너가 보이지 않는다 | catalog/templatetags/member.py(공용) · templates/partials/header_extra.html(공용) · templates/base.html(공용) · catalog/context_processors.py:member(공용) | T-PRICING-009-FUNC-001 → test_p6_no_banner_for_basic | P6 |

## 문제 3

| 기능 ID | 기능 | 코드(파일:함수) | 테스트(ID → 이름) | 검증 기준 번호 |
|---|---|---|---|---|
| F-PICKUP-001 | 규칙을 모두 지킨 예약은 받고, 예약 1건과 매장 알림 1건을 저장한다 | reservations/urls.py(공용) · reservations/views.py:reservation_new · reservations/models.py:Reservation · reservations/models.py:Notification · reservations/status.py:daily_status · templates/reservations/done.html · templates/reservations/_status.html | T-PICKUP-001-FUNC-001 → test_ok_reservation_and_notification_saved | OK |
| F-PICKUP-002 | 픽업 시각은 영업시간 안, 마감 30분 전까지만 받는다 | reservations/views.py:reservation_new · reservations/models.py:PickupSetting · bakery/settings.py:RESERVATION_LAST_PICKUP_MINUTES(공용) · reservations/status.py:daily_status · templates/reservations/new.html · templates/reservations/done.html · templates/reservations/_status.html | T-PICKUP-002-FUNC-001 → test_rp2_opening_hours | RP2 |
| F-PICKUP-003 | 픽업은 지금부터 2시간 뒤부터 받는다 | reservations/views.py:reservation_new · bakery/settings.py:RESERVATION_LEAD_HOURS(공용) · reservations/status.py:daily_status · templates/reservations/new.html · templates/reservations/done.html · templates/reservations/_status.html | T-PICKUP-003-FUNC-001 → test_rp3_two_hours_ahead | RP3 |
| F-PICKUP-004 | 픽업 날짜는 오늘부터 7일 이내만 받는다 | reservations/views.py:reservation_new · bakery/settings.py:RESERVATION_MAX_DAYS(공용) · reservations/status.py:daily_status · templates/reservations/new.html · templates/reservations/done.html · templates/reservations/_status.html | T-PICKUP-004-FUNC-001 → test_rp4_within_seven_days | RP4 |
| F-PICKUP-005 | 한 번에 1~10개만 받는다 | reservations/views.py:reservation_new · bakery/settings.py:RESERVATION_MAX_QUANTITY(공용) · reservations/status.py:daily_status · templates/reservations/new.html · templates/reservations/done.html · templates/reservations/_status.html | T-PICKUP-005-FUNC-001 → test_rp5_one_to_ten | RP5 |
| F-PICKUP-006 | 같은 시각에 몰린 예약이 하루 한도를 넘으면 남은 수량을 안내하고 거절한다 | reservations/views.py:reservation_new · reservations/models.py:DailyCapacity · reservations/models.py:Reservation · bakery/settings.py:RESERVATION_DEFAULT_DAILY_LIMIT(공용) · reservations/status.py:daily_status · templates/reservations/new.html · templates/reservations/done.html · templates/reservations/_status.html | T-PICKUP-006-FUNC-001 → test_rp6_same_time_over_limit | RP6 |
| F-PICKUP-007 | 여러 규칙을 함께 어기면 우선순위가 가장 높은 안내 하나만 보인다 | reservations/views.py:reservation_new · reservations/models.py:PickupSetting · bakery/settings.py:RESERVATION_*(공용) · reservations/status.py:daily_status · templates/reservations/new.html · templates/reservations/_status.html | T-PICKUP-007-FUNC-001 → test_prio_highest_message_only | PRIO |
| F-PICKUP-008 | 휴무 요일에는 거절하고, 휴무가 아닌 요일에는 받는다 | reservations/views.py:reservation_new · reservations/models.py:PickupSetting · reservations/status.py:daily_status · templates/reservations/new.html · templates/reservations/done.html · templates/reservations/_status.html | T-PICKUP-008-REG-001 → test_c1_closed_weekday<br>T-PICKUP-008-REG-002 → test_c1_closed_message_priority | C1 |
| F-PICKUP-009 | 하루 한도는 시각이 달라도 그날 합계로 센다 | reservations/views.py:reservation_new · reservations/models.py:DailyCapacity · reservations/models.py:Reservation · reservations/status.py:daily_status · templates/reservations/new.html · templates/reservations/done.html · templates/reservations/_status.html | T-PICKUP-009-REG-001 → test_c2_daily_total_across_times | C2 |
| F-PICKUP-010 | 하루 한도는 매장 · 상품 · 날짜마다 따로 세고, 한도를 정하지 않은 상품은 20개까지 받는다 | reservations/views.py:reservation_new · reservations/models.py:DailyCapacity · reservations/models.py:Reservation · bakery/settings.py:RESERVATION_DEFAULT_DAILY_LIMIT(공용) · reservations/status.py:daily_status · templates/reservations/new.html · templates/reservations/done.html · templates/reservations/_status.html | T-PICKUP-010-FUNC-001 → test_rp7_limit_per_store_product_date<br>T-PICKUP-010-FUNC-002 → test_rp7_default_limit_twenty | RP7 |
| F-PICKUP-011 | 「예약 현황」 표에 픽업 날짜 · 매장 · 상품별 예약 합계와 하루 한도, 상태가 보인다 | reservations/views.py:reservation_new · reservations/status.py:daily_status · reservations/models.py:PickupSetting.label · reservations/models.py:DailyCapacity · reservations/models.py:Reservation · bakery/settings.py:RESERVATION_DEFAULT_DAILY_LIMIT(공용) · templates/reservations/new.html · templates/reservations/done.html · templates/reservations/_status.html | T-PICKUP-011-FUNC-001 → test_rp8_status_table_totals<br>T-PICKUP-011-FUNC-002 → test_rp8_status_after_reservation | RP8 |

## 공용 코드

파일 단위로 본다. 여기 있는 파일이 바뀌면 전부 돌린다.

| 파일 | 공용인 이유 |
|---|---|
| templates/base.html | 모든 화면의 바탕 템플릿이다 |
| templates/partials/nav_extra.html | `base.html`이 모든 화면의 메뉴에 넣는다 |
| templates/partials/header_extra.html | `base.html`이 모든 화면의 머리글(등급 선택 · 배너)에 넣는다 |
| catalog/templatetags/member.py | `header_extra.html`이 모든 화면에서 불러온다(배너의 할인율). 목록 · 상세 · 장바구니 · 주문의 회원가도 여기서 계산한다 |
| catalog/context_processors.py | 모든 화면에 회원 등급과 장바구니 수를 넘긴다 |
| catalog/models.py | 상품 · 매장 모델을 홈 · 목록 · 상세 · 장바구니 · 주문 · 픽업 예약이 함께 쓴다 |
| catalog/urls.py | 상품 화면의 주소이고, 모든 화면의 메뉴 링크가 쓴다 |
| reservations/urls.py | 모든 화면의 메뉴에 있는 「픽업 예약」 링크가 쓴다 |
| bakery/settings.py | 모든 요청이 쓰는 설정이다(할인율 · 예약 규칙의 숫자 포함) |
| bakery/urls.py | 모든 주소가 여기서 시작한다 |
| bakery/diagnostics.py | 모든 요청이 지나는 미들웨어다(고치지 않는 파일) |
