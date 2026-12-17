# 문제 2 원인 분석 — 골드 회원 금액이 화면마다 다르다

- 이번 단계에서 앱 코드는 고치지 않았다. 원인과 범위만 정한다.
- 읽은 자료: `docs/request-2.md` · `docs/rules-2.md` · `notes/problems.md` · `notes/keep-2.md` · `harness/CONTRACT-2.md` 「문제 기록」 · `harness/problems/p2_member_price.py`
- 「추측」이라고 쓴 것 말고는 코드(파일:줄), 측정 기록, 메모리에서 돌린 결과로 확인했다.

## 1. 원인

골드 회원가를 네 곳이 따로 계산한다. 그중 장바구니만 끝자리를 **반올림**하고, 나머지 세 곳은 **버린다**. 장바구니 · 주문 · 배너는 할인율도 설정에서 읽지 않고 숫자로 직접 적었다.

### 요청이 지나가는 길

모든 주소는 `bakery/urls.py:4`에서 `catalog/urls.py`로 간다. 등급은 `POST /member/tier/`(`catalog/shop_views.py:32-37`)가 세션 `member_tier`에 적는다.

| 화면 | 주소 → 뷰 | 회원가를 계산하는 코드 | 보여 주는 곳 |
|---|---|---|---|
| 목록 | `catalog/urls.py:9` → `catalog/views.py:27` | 필터 `catalog/templatetags/member.py:14-18` | `templates/catalog/product_list.html:22` |
| 상세 | `catalog/urls.py:10` → `catalog/shop_views.py:14` | `catalog/shop_views.py:17-19` | `templates/catalog/product_detail.html:9` |
| 장바구니 | `catalog/urls.py:12` → `catalog/shop_views.py:59` | `catalog/shop_views.py:68-72` | `templates/catalog/cart.html:13,15,20` |
| 주문 | `catalog/urls.py:15` → `catalog/shop_views.py:79` | `catalog/shop_views.py:91-94`, 저장 96-99 | 저장한 값을 `catalog/shop_views.py:104-106`이 읽어 `templates/catalog/order_complete.html:12,14,19` |
| 배너 | 모든 화면 → `templates/base.html:57` | 계산 없음(문구를 직접 적음) | `templates/partials/header_extra.html:11` |

등급은 `catalog/context_processors.py:6-13`이 모든 템플릿에 넘긴다. 금액은 `catalog/templatetags/bakery_format.py:9-12`의 `won`이 「3,910원」으로 바꾼다. 이 필터는 자르거나 반올림하지 않으므로 갈라지는 곳이 아니다.

### 갈라지는 곳

| 화면 | 할인율 | 끝자리 |
|---|---|---|
| 목록 | 설정(`member.py:16`) | 버림 |
| 상세 | 설정(`shop_views.py:17`) | 버림 |
| 장바구니 | `0.9` 직접 적음(`shop_views.py:70`) | **반올림**(`ROUND_HALF_UP`) |
| 주문 | `0.9` 직접 적음(`shop_views.py:92`) | 버림 |
| 배너 | 「10%」 직접 적음(`header_extra.html:11`) | 없음 |

### 손으로 푼 계산 (정가 4,350원, 골드 10%)

| 화면 | 중간값 | 결과 |
|---|---|---|
| 목록 · 상세 | 4,350 × (100 − 10) = 391,500 → ÷ 100 = 3,915 → 3,915 − 5 | **3,910원** |
| 장바구니 단가 | 4,350 × 0.9 = 3,915.0 → 10원 단위 391.5 → 반올림 392 → × 10 | **3,920원** |
| 장바구니 합계 | 3,920 × 2 | 7,840원 |
| 주문 단가 | 4,350 × 0.9 = 3,915.0 → 정수 3,915 → ÷ 10의 몫 391 → × 10 | 3,910원 |
| 주문 금액 | 3,910 × 2 | 7,820원 |

부동소수점: `0.9`는 실제로 0.90000000000000002220…이지만, `4350 * 0.9`의 결과는 정확히 3915.0이다(`Decimal(4350*0.9)` = 3915). 그래서 3,920원은 오차가 아니라 반올림 때문에 나온다. 0~100,000원의 모든 정가에서 주문의 계산(`int(정가 * 0.9) // 10 * 10`)은 규칙과 한 번도 다르지 않았다.

### 계산과 측정 비교

측정 기록: `harness/results/2/measure-repro.json`

| 자리 | 코드로 계산한 값 | 「재현」에서 잰 값 | 같나 |
|---|---|---|---|
| 목록의 골드 회원가 | 3,910원 | 3,910원 | 같다 |
| 상세 회원가 | 3,910원 | 3,910원 | 같다 |
| 장바구니 단가 / 합계 | 3,920원 / 7,840원 | 3,920원 / 7,840원 | 같다 |
| 주문 완료 금액 | 7,820원 | 7,820원 | 같다 |
| 헤더 배너 | 「골드 회원 10% 할인」 | 「골드 회원 10% 할인」 | 같다 |

### 원인 후보를 거른 결과

| 후보 | 다섯 자리와 맞나 | 판단 |
|---|---|---|
| 장바구니만 10원 단위 반올림 | 모두 맞다 | **원인** |
| `0.9`의 부동소수점 오차 | 아니다. 중간값이 정확히 3915.0이고, 같은 `0.9`를 쓰는 주문은 3,910원이다 | 아니다 |
| 할인율이 화면마다 다르다 | 아니다. 지금은 네 곳 모두 10%다 | 금액 차이의 원인은 아니다. 할인율을 바꿀 때의 문제(2절)다 |
| 표시 필터 `won`의 반올림 | 아니다. 정수를 글자로 바꾸기만 한다 | 아니다 |

### 다른 상품에서는

정가의 끝 두 자리가 10~50이면 장바구니가 10원 비싸고, 00 · 60~90이면 같다(0~100,000원의 10원 단위 정가 10,001개 중 5,000개가 다르고, 차이는 늘 +10원).

- 5,000원(치즈 타르트): 4,500원으로 모든 화면이 같다.
- 2,990원(우유 식빵): 2,691 → 2,690원으로 모든 화면이 같다.
- seed의 일반 상품은 정가가 50원 단위라(`catalog/seeding.py:92`), 끝이 50원인 상품은 모두 장바구니가 10원 비싸다.

## 2. 할인율을 15%로 바꾸려면 몇 곳인가: 4곳

| 종류 | 곳 | 파일:줄 | 지금 값 |
|---|---|---|---|
| 설정값 | 1 | `bakery/settings.py:69` | `"gold": 10` |
| 화면 코드의 하드코딩(계산) | 2 | `catalog/shop_views.py:70`(장바구니) · `catalog/shop_views.py:92`(주문) | `0.9` |
| 화면 문구 | 1 | `templates/partials/header_extra.html:11` | 「골드 회원 10% 할인」 |

측정 도구의 「15%로 바꿀 곳」도 4곳이다(설정 1 + 따라오지 않는 화면 3).

설정만 15%로 바꿨을 때(측정 기록 `screens_15`):

| 화면 | 규칙으로 계산한 값 | 보인 값 | 따라오나 |
|---|---|---|---|
| 목록 | 3,690원 | 3,690원 | 따라온다 |
| 상세 | 3,690원 | 3,690원 | 따라온다 |
| 장바구니 | 3,690원 | 3,920원 | 따라오지 않는다 |
| 주문 | 3,690원 | 3,910원 | 따라오지 않는다 |
| 배너 | 「골드 회원 15% 할인」 | 「골드 회원 10% 할인」 | 따라오지 않는다 |

- 규칙 계산: 4,350 × 85 ÷ 100 = 3,697.5 → 10원 미만 버림 → 3,690원
- **4곳을 모두 바꿔도 장바구니는 틀린다.** 70줄의 `0.9`를 `0.85`로만 바꾸면 3,697.5가 10원 단위로 반올림되어 3,700원이다. 반올림도 함께 고쳐야 한다.

4곳에 넣지 않은 숫자(동작에 영향이 없다):

| 종류 | 파일:줄 |
|---|---|
| 코드 주석 | `catalog/shop_views.py:69` · `catalog/shop_views.py:92`(줄 끝) |
| 테스트 도구 설명문(고치지 않는 파일) | `catalog/tests/pricing_flow.py:9` |
| 업무 규칙의 예시(고치지 않는 파일) | `docs/rules-2.md:18` · `docs/rules-2.md:25` |

## 3. 고칠 방법 비교

| 비교 | 방법 A: 이미 있는 필터 파일로 모으기 | 방법 B: 계산 파일을 새로 만들기 |
|---|---|---|
| 하는 일 | `member.py`의 `member_price`를 상세 · 장바구니 · 주문도 부른다. 같은 파일에 할인율 필터를 더해 배너가 쓴다 | `catalog/pricing.py`에 할인율과 회원가 함수를 둔다. 필터와 뷰가 부르고, 배너 할인율은 context processor가 넘긴다 |
| 바꾸는 파일 | **3개**: `catalog/templatetags/member.py` · `catalog/shop_views.py` · `templates/partials/header_extra.html` | **5개**: 새 파일 `catalog/pricing.py` · `catalog/templatetags/member.py` · `catalog/shop_views.py` · `catalog/context_processors.py` · `templates/partials/header_extra.html` |
| 제약 1(설정 한 곳) | 지킨다 | 지킨다 |
| 제약 2(화면 코드에 숫자 · 끝자리 규칙 없음) | 뷰와 템플릿에는 없다. 필터 파일 한 곳에만 있다 | 뷰와 템플릿에는 없다. `pricing.py` 한 곳에만 있다 |
| 제약 3(설정값은 운영팀이 바꾼다) | 지킨다. 설정 파일을 바꾸지 않는다 | 지킨다 |
| 제약 4(표시 형식 · 화면 구성) | 지킨다 | 지킨다 |
| 결과가 잘못 바뀔 위험 | 일반 등급의 끝자리(아래 「조심할 것」) | 같다. 모든 화면이 지나는 context processor도 바뀐다 |
| 단점 | 뷰가 템플릿 필터 파일을 가져다 쓴다. 계산의 자리로는 이름이 어색하다 | 파일이 2개 더 바뀐다 |

**추천: 방법 A.** 규칙과 제약을 지키면서 바꾸는 파일이 적다. 목록이 이미 이 필터로 맞는 값을 낸다.

제약 2의 「화면 코드(뷰·템플릿)」에 필터 파일까지 넣어 읽는다면 방법 B가 맞다. 이 판단은 사람이 한다.

### 파일이 더 적지만 추천하지 않는 방법

- 파일 1개(`catalog/shop_views.py`의 70줄만 버림으로): C1은 풀리지만 `0.9`와 배너의 「10%」가 남는다. G1 · G2와 제약 1 · 2를 만족하지 못한다.
- 파일 2개(`catalog/shop_views.py` · `templates/partials/header_extra.html`): 목록 필터와 뷰가 설정을 따로 읽어 설정 참조가 1곳이 되지 않는다(G2).

### 방법 A를 메모리에서 바꿔 본 결과

앱 파일은 바꾸지 않고, 바꾼 글을 메모리에서 실행했다. DB도 메모리 DB를 썼다.

| 조건 | 지금 | 방법 A | 통과 조건 |
|---|---|---|---|
| C1 장바구니 단가 / 합계 | 3,920원 / 7,840원 | 3,910원 / 7,820원 | 상세 3,910원 / 주문 7,820원과 같다 |
| G1 15%에서 따라오는 화면 | 2/5 | 5/5 | 5/5 |
| G2 설정 참조 · 하드코딩 | 2곳 · 3곳 | 1곳 · 0곳 | 1곳 · 0곳 |
| 일반 등급, 정가 4,355원 | 모든 화면 4,355원 | 모든 화면 4,355원 | 정가(P1) |
| 골드, 정가 5,000원 / 2,990원 | 4,500원 / 2,690원 | 4,500원 / 2,690원 | 규칙 값(P2) |
| 10% 때 한 주문을 15%에서 다시 열기 | 3,910원 / 7,820원 | 3,910원 / 7,820원 | 그대로 |

### 고칠 때 조심할 것

- **일반 등급은 정가를 그대로 돌려준다.** 지금 `member_price`는 일반 등급도 10원 미만을 버린다. 일반 등급에는 이 값을 보여 주지 않아 드러나지 않을 뿐이다. 그대로 장바구니 · 주문에 쓰면 4,355원이 4,350원이 된다(P1 위반). seed의 정가는 모두 10원 단위라 화면 데이터로는 보이지 않는다.
- 배너 템플릿에는 `{% load member %}`를 직접 넣는다. `include`한 템플릿은 부른 쪽의 `load`를 물려받지 않는다. 빠뜨리면 모든 화면이 오류가 난다.
- 설명문에도 「10%」나 `settings.MEMBER_DISCOUNT_RATES`를 적지 않는다. `source_report()`는 파이썬의 `#` 주석만 빼고, 독스트링과 HTML 주석은 센다.
- 계산은 지금 목록 · 상세처럼 정수로 한다(정가 × (100 − 할인율) // 100).
- 쓰지 않게 되는 `Decimal` · `ROUND_HALF_UP` · `settings` import는 `catalog/shop_views.py`에서 함께 지운다.
- 주문은 계산한 단가를 계속 `OrderLine`에 저장한다. 주문 완료 화면에서 다시 계산하지 않는다.

## 4. 영향 범위

- 수정 파일: `catalog/templatetags/member.py` · `catalog/shop_views.py` · `templates/partials/header_extra.html`
- 건드리지 않을 파일: `bakery/settings.py` · `catalog/context_processors.py` · `catalog/views.py` · `catalog/models.py` · `catalog/urls.py` · `catalog/templatetags/bakery_format.py` · `templates/base.html` · `templates/catalog/` · `reservations/` · `templates/reservations/` · `docs/` · `harness/`의 `.py` · seed · 제공 테스트 도구
- 함께 영향받는 화면: 홈 `/` · 픽업 예약 `/reservations/new/` 등 모든 화면의 머리글(배너), 상품 목록(`member_price` 필터)

| 영향을 받는 기능 | 바꿀 코드 | 쓰는 곳 |
|---|---|---|
| 목록: 골드 회원가 칸 (P2) | `member.py:member_price` | `product_list.html:22` |
| 상세: 골드 회원가 (P2) | `member.py:member_price` · `shop_views.py:product_detail` | `product_detail.html:9` |
| 장바구니: 골드 단가 (C1, P2) | `member.py:member_price` · `shop_views.py:cart_view` | `cart.html:13` |
| 장바구니 · 주문: 줄 금액과 합계 (P3) | `shop_views.py:cart_view` · `order_create` | `cart.html:15,20` · `order_complete.html:14,19` |
| 주문 완료: 골드 단가 (P2) | `member.py:member_price` · `shop_views.py:order_create` | `order_complete.html:12` |
| 장바구니 · 주문: 일반 등급은 정가 (P1) | `member.py:member_price` · `shop_views.py:cart_view` · `order_create` | `cart.html:13` · `order_complete.html:12` |
| 모든 화면: 배너의 할인율 (P4) | `member.py`의 할인율 필터(추가) · `header_extra.html` | `base.html:57` |
| 할인율 설정만 바꾸면 다섯 화면이 따라감 (G1, G2) | 세 파일 모두 | 위와 같다 |
| **이미 한 주문의 금액은 할인율을 바꿔도 그대로 (새 기능)** | `shop_views.py:order_create` | `shop_views.py:105-106` → `order_complete.html:12-19` |
| **일반 등급에는 할인 배너가 보이지 않음 (새 기능)** | `header_extra.html` | `base.html:57` |

### 왜 이 세 파일인가 — 쓰는 곳을 검색한 결과

검색한 곳: `catalog/` · `reservations/` · `templates/` · `bakery/`의 `.py`와 `.html`(테스트 · 마이그레이션 제외)

**검색 1. `MEMBER_DISCOUNT_RATES`**

| 찾은 곳 | 무엇 | 바꾸나 |
|---|---|---|
| `bakery/settings.py:69` | 설정값 | 그대로(운영팀이 바꾼다) |
| `catalog/shop_views.py:17` | 상세가 읽는다 | **바꾼다**(없앤다) |
| `catalog/templatetags/member.py:16` | 목록 필터가 읽는다 | **바꾼다**(유일한 자리로 남긴다) |

**검색 2. 할인 숫자 · 문구(`0.9` · `10%`)**

| 찾은 곳 | 무엇 | 바꾸나 |
|---|---|---|
| `catalog/shop_views.py:69` | 주석 | **바꾼다** |
| `catalog/shop_views.py:70` · `92` | 장바구니 · 주문 계산 | **바꾼다** |
| `templates/partials/header_extra.html:11` | 배너 문구 | **바꾼다** |

`Decimal("0.1")`(`catalog/models.py:69`, 별점)과 `0.1`(`catalog/seeding.py:120`, 숨김 리뷰 비율)은 할인과 무관해 그대로 둔다.

**검색 3. `member_price`**

| 찾은 곳 | 무엇 | 바꾸나 |
|---|---|---|
| `catalog/templatetags/member.py:14` | 필터 정의 | **바꾼다** |
| `catalog/templatetags/member.py:4` | 설명문의 사용 예 | 그대로 |
| `catalog/shop_views.py:19` · `22` | 상세의 지역 변수와 템플릿에 넘기는 이름 | **바꾼다**(넘기는 이름은 그대로) |
| `templates/catalog/product_list.html:22` | 목록의 회원가 칸 | 그대로 |
| `templates/catalog/product_detail.html:9` | 상세의 회원가 | 그대로 |

`show_member_price`(`catalog/shop_views.py:23`, `catalog/context_processors.py:11`, 목록 14 · 22줄, 상세 9줄)는 칸을 보일지 정할 뿐 금액과 무관해 그대로 둔다.

**검색 4. `unit_price` · `line_total`**: 계산은 `catalog/shop_views.py:70-74` · `92-97`뿐이다. `templates/catalog/cart.html:13,15`와 `templates/catalog/order_complete.html:12,14`는 받은 값을 보여 주기만 해서 그대로 둔다. `catalog/models.py:101-102`는 저장하는 칸이다.

**검색 5. `header_extra`**: 쓰는 곳은 `templates/base.html:57` 하나다. 모든 화면이 `base.html`을 쓰므로 배너는 픽업 예약에도 보인다(메모리 실행으로 `/` · `/reservations/new/` · `/cart/`를 확인했다).

**검색 6. `reservations/`**: 회원 등급 · 할인율 · 세션을 쓰는 코드가 없다. 공용 머리글로만 이어진다.

일부만 바꾸면 무엇이 남나:

| 바꾸는 파일 | 남는 문제 |
|---|---|
| `member.py`만 | 장바구니 3,920원, 15%에서 2/5, 하드코딩 3곳이 그대로다 |
| `shop_views.py`만 | 배너의 「10%」가 남는다. 일반 등급 처리를 뷰에 남겨야 P1이 지켜진다 |
| `header_extra.html`만 | 장바구니 3,920원이 그대로다. 할인율을 가져올 필터도 없다 |
| **셋 다** | 없음(메모리 실행에서 C1 · G1 · G2의 조건을 만족) |

### 체크리스트(`notes/keep-2.md`)에 없는 기능

체크리스트에는 P1에 해당하는 한 줄만 있다. 다음이 없다.

- P2 골드 회원가, P3 줄 금액과 합계, P4 배너의 할인율
- 새 기능: 이미 한 주문의 금액은 할인율을 바꿔도 그대로다
- 새 기능: 일반 등급에는 할인 배너가 보이지 않는다
- P1의 정답 데이터셋에 10원 미만 끝자리가 있는 정가(4,355원 → 일반 4,355원)가 없다. 「조심할 것」의 실수는 이 데이터가 있어야 잡힌다.

## 5. 아직 확인하지 않은 것

- 실제 파일을 고친 뒤의 결과는 확인하지 않았다. 수정한 뒤 `check.py 2 --label after`로 확인한다.
- 방법 B는 실행해 보지 않았다. 결과 값이 같다는 것은 추측이다.
- 할인율이 정수가 아닐 때(예: 12.5)는 확인하지 않았다. 업무 규칙에 정해진 것이 없다.
- 골드 할인율이 0%일 때 배너를 숨길지는 업무 규칙에 없다. 추천안대로면 「골드 회원 0% 할인」이 보인다(추측).
