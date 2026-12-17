# 문제 1 원인 분석 — 상품 목록이 점점 느려진다

- 이번 단계에서 앱 코드는 고치지 않았다. 원인과 범위만 정한다.
- 읽은 자료: `docs/request-1.md` · `docs/rules-1.md` · `notes/problems.md` · `harness/CONTRACT-1.md` 「문제 기록」
- 「추측」이라고 쓴 것 말고는 코드(파일:줄)나 측정 출력으로 확인했다.

## 1. 원인

목록 쿼리는 상품만 읽어 온다. 종류 · 재료 · 재고 · 리뷰는 템플릿이 상품을 한 줄씩 그릴 때마다 따로 DB에 묻는다(N+1 쿼리 = 목록 1번 + 상품마다 추가 쿼리).

### 요청이 지나가는 길

1. 주소: `/products/` → `bakery/urls.py:4` → `catalog/urls.py:9` → `views.product_list`
2. 뷰: `catalog/views.py:29`가 상품만 고른다. 종류 · 재료 · 재고 · 리뷰를 함께 읽어 오는 코드(`select_related` · `prefetch_related`)가 없다.
3. 템플릿: `templates/catalog/product_list.html:17`이 상품마다 반복하면서 관련 값을 부른다.
4. 모델: `catalog/models.py:51-72`의 세 속성은 부를 때마다 쿼리를 1번 실행한다. 결과를 기억해 두지 않는다.

### 상품 1개마다 나가는 쿼리: 5개

| 화면 칸 | 템플릿 (`product_list.html`) | 쿼리를 실행하는 코드 | 쿼리 |
|---|---|---|---|
| 종류 | 20줄 `product.category.name` | `catalog/models.py:43` 외래 키를 처음 읽을 때 | 1 |
| 주요 재료 | 23줄 `product.ingredient_names` | `catalog/models.py:54` | 1 |
| 재고 | 24줄 `product.stock_total`(`with`로 한 번만 부른다) | `catalog/models.py:62` | 1 |
| 별점 | 27줄 `product.rating_summary` — `class`를 정할 때와 글자를 보일 때 **두 번** 부른다 | `catalog/models.py:68` | 2 |

### 상품 수와 무관한 쿼리: 2~3개

| 쿼리 | 코드 | 전체 | 종류 선택 |
|---|---|---|---|
| 상품 목록(5줄의 `length`가 읽은 결과를 17줄이 다시 쓴다) | `catalog/views.py:29` | 1 | 1 |
| 종류 필터와 상품 수 | `catalog/views.py:11` | 1 | 1 |
| 고른 종류 찾기 | `catalog/views.py:33` | 0 | 1 |

세션은 쿠키에 있어(`bakery/settings.py:31`) 쿼리가 없다. 골드 회원의 회원가 칸도 계산만 한다(`catalog/templatetags/member.py:14-18`).

### 계산과 측정 비교

| 화면 | 상품 수 | 코드로 계산한 쿼리 수 | 잰 쿼리 수 | 같나 |
|---|---|---|---|---|
| 케이크 | 20 | 3 + 5×20 = 103 | 103 | 같다 |
| 식빵·하드빵 | 120 | 3 + 5×120 = 603 | 603 | 같다 |
| 전체 | 600 | 2 + 5×600 = 3,002 | 3,002 | 같다 |

세 화면 모두 맞으므로 원인으로 본다.

## 2. 고칠 방법 비교

| 비교 | 방법 A: 관련 데이터를 한꺼번에 미리 읽기 | 방법 B: DB에서 합계를 계산해 붙이기 |
|---|---|---|
| 하는 일 | 뷰에서 `select_related`(종류) · `prefetch_related`(재료 · 재고와 매장 · 리뷰)로 읽고, 모델 속성은 미리 읽은 데이터로 계산한다 | 뷰에서 재고 합 · 별점 합 · 리뷰 수를 하위 쿼리(`Subquery`)로 붙이고, 템플릿이 그 값을 쓴다 |
| 바꾸는 파일 | **2개**: `catalog/views.py` · `catalog/models.py` | **3개**: `catalog/views.py` · `templates/catalog/product_list.html` · 별점과 재료의 표시 형식을 둘 파일(`catalog/models.py` 또는 템플릿 필터) |
| 고친 뒤 쿼리 수(계산) | 전체 5개, 종류 선택 6개 | 전체 3개, 종류 선택 4개(재료는 미리 읽기) |
| 화면 값이 바뀔 위험 | 낮다. 반올림과 「외 N개」 코드를 그대로 쓴다 | 높다. 재고와 리뷰를 한 쿼리에서 JOIN하면 합계가 부풀고, 반올림(R5)을 다시 맞춰야 한다 |
| 단점 | 리뷰를 모두 메모리로 읽는다 | 별점 계산이 목록과 상세 두 곳으로 나뉜다 |

**추천: 방법 A.** 바꾸는 파일이 적고, 값을 만드는 코드를 그대로 쓴다. 쿼리 수도 G1 기준(8개 이하)에 든다.

A의 쿼리 수: 상품+종류 1 · 재료 1 · 재고+매장 1 · 리뷰 1 · 종류 필터 1 = 5개. 종류를 고르면 1개를 더해 6개.

### 고칠 때 조심할 것

- **뷰에 미리 읽기만 넣으면 부족하다.** 모델 속성이 `.order_by()` · `.filter()` · `.aggregate()`를 쓰면 미리 읽은 데이터를 쓰지 않고 다시 쿼리한다. 그래서 `models.py`도 바꿔야 한다.
- 재료의 가나다순(R3), 영업 중인 매장만(R4), 숨김 리뷰 제외와 반올림(R5)을 빠뜨리지 않는다.
- 상품 상세는 미리 읽기 없이 `rating_summary`를 부른다. 그때도 같은 값이 나와야 한다.
- 페이지 나누기(제약 1)와 화면 캐시(제약 2)는 쓰지 않는다.

### 검토했지만 추천하지 않는 방법: 파일 1개

`views.py`에서만 화면용 행 데이터를 만들면 파일 1개로도 된다. 하지만 재료 줄이기 · 재고 합 · 별점 반올림 규칙을 뷰에 복사해야 한다. 특히 별점은 상세가 모델 속성을 계속 쓰므로, 한쪽만 고치면 두 화면의 값이 달라진다. 파일 수만 보면 가장 적어서 여기에 남긴다.

## 3. 영향 범위

- 수정 파일: `catalog/views.py` · `catalog/models.py`
- 건드리지 않을 파일: `templates/catalog/product_list.html` · `templates/catalog/product_detail.html` · `catalog/shop_views.py` · `catalog/templatetags/` · `catalog/context_processors.py` · `reservations/` · `bakery/` · `docs/` · `harness/`의 `.py` · seed · 제공 테스트 도구
- 함께 영향받는 화면: **상품 상세** `/products/<slug>/`의 리뷰 제목 옆 별점. 목록과 같은 `rating_summary`를 쓴다(`templates/catalog/product_detail.html:21`).

| 영향을 받는 기능 | 바꿀 코드 | 쓰는 곳 |
|---|---|---|
| 목록: 판매 중인 상품만 보인다 (R1) | `views.py:product_list` | `product_list.html:17` |
| 목록: 종류 순서, 상품명 가나다순 (R2) | `views.py:product_list` | `product_list.html:17` |
| 목록: 종류를 고르면 그 종류만 보인다 (새 기능) | `views.py:product_list` | `product_list.html:9,17` |
| 목록: 종류 칸의 종류 이름 (새 기능) | `views.py:product_list` | `product_list.html:20` |
| 목록: 주요 재료 3개와 「외 N개」 (R3) | `models.py:ingredient_names` | `product_list.html:23` |
| 목록: 영업 매장 재고 합과 「품절」 (R4) | `models.py:stock_total` | `product_list.html:24-25` |
| 목록: 별점과 리뷰 수, 「리뷰 없음」 (R5) | `models.py:rating_summary` | `product_list.html:27` |
| 목록: 재고 · 리뷰 변경이 다음 요청에 보인다 (R7) | `views.py:product_list` · 두 속성 | `product_list.html:24-27` |
| **상세: 리뷰 제목 옆 별점과 리뷰 수 (새 기능)** | `models.py:rating_summary` | `product_detail.html:21` |

영향이 없다고 본 곳(세 속성의 이름을 앱 전체에서 검색했다):

- 상세의 재료 · 매장별 재고 · 리뷰 본문: `catalog/shop_views.py:24-26`이 따로 읽는다.
- 홈: `category_nav`를 쓰지만 이 함수는 바꾸지 않는다.
- 장바구니 · 주문 · 픽업 예약: 세 속성을 쓰지 않는다.

### 왜 이 두 파일인가 — 쓰는 곳을 검색한 결과

검색한 곳: `catalog/` · `reservations/` · `templates/` · `bakery/`의 `.py`와 `.html`

**검색 1. `ingredient_names` · `stock_total` · `rating_summary`** (7줄, 전부)

| 찾은 곳 | 무엇 | 바꾸나 |
|---|---|---|
| `catalog/models.py:52` · `60` · `66` | 세 속성의 정의. 쿼리는 54 · 62 · 68줄에서 나간다 | **바꾼다** |
| `templates/catalog/product_list.html:23` | 목록의 재료 | 그대로 |
| `templates/catalog/product_list.html:24` | 목록의 재고 | 그대로 |
| `templates/catalog/product_list.html:27` | 목록의 별점(두 번) | 그대로 |
| `templates/catalog/product_detail.html:21` | 상세의 별점 | 그대로(값이 같은지 테스트로 지킨다) |

**검색 2. `product_list`**: 정의는 `catalog/views.py:27`, 부르는 주소는 `catalog/urls.py:9` 하나다. 나머지는 템플릿 이름(`catalog/views.py:40`), 이 화면으로 가는 링크, 설명 주석(`bakery/diagnostics.py:7`)이다. 그래서 이 뷰를 바꿔도 다른 화면의 뷰는 바뀌지 않는다.

**검색 3. `select_related` · `prefetch_related`**: `catalog/shop_views.py:25` · `106`, `reservations/views.py:20` · `21` · `31`, `reservations/status.py:23`, `reservations/seeding.py:44`에 있고, `catalog/views.py`에는 없다. 픽업 예약 화면은 상품을 종류와 함께 읽는데(`reservations/views.py:21`) 상품 목록은 그렇지 않다(`catalog/views.py:29`).

한 파일만 바꾸면 어떻게 되나(코드로 계산한 값, 전체 600개):

| 바꾸는 파일 | 상품마다 남는 쿼리 | 전체 목록 쿼리 수 |
|---|---|---|
| `views.py`에 미리 읽기만 추가 | 4(재료 1 · 재고 1 · 별점 2) | 2 + 미리 읽기 3 + 4×600 = 2,405 |
| `models.py`의 속성만 변경 | 줄지 않는다(미리 읽은 데이터가 없어 다시 묻는다) | 3,002 이상 |
| **둘 다** | 0 | 5 |

## 4. 아직 확인하지 않은 것

- 고친 뒤 쿼리 수 5~6개는 계산한 값이다. 수정한 뒤 `check.py 1 --label after`로 확인한다.
- 시간도 크게 줄 것으로 본다(추측). 리뷰를 모두 읽는 비용이 얼마인지는 재지 않았다.
