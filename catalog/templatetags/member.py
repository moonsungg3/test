"""회원 등급의 할인율과 회원가. 템플릿 필터로도, 뷰에서 함수로도 쓴다.

    {% load member %}
    {{ product.price|member_price:member_tier|won }}
    {{ member_tier|discount_rate }}
"""

from django import template
from django.conf import settings

register = template.Library()


@register.filter
def discount_rate(tier):
    """회원 등급에 적용하는 할인율(%)을 운영 설정에서 읽는다."""
    return settings.MEMBER_DISCOUNT_RATES[tier]


@register.filter
def member_price(price, tier):
    """정가와 회원 등급으로 회원가(원)를 계산한다. 모든 화면이 이 값을 쓴다."""
    if tier == "basic":
        return price  # 일반 등급은 정가 그대로(끝자리도 버리지 않는다)
    discounted = price * (100 - discount_rate(tier)) // 100
    return discounted - discounted % 10  # 10원 미만 버림
