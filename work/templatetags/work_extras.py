from decimal import Decimal, InvalidOperation

from django import template

register = template.Library()


@register.filter
def get_item(d, key):
    return d.get(key, '') if d else ''


def _group_indian(digits):
    """Group a string of digits Indian-style: last 3 together, then pairs. '123456' -> '1,23,456'."""
    if len(digits) <= 3:
        return digits
    last3, rest = digits[-3:], digits[:-3]
    parts = []
    while len(rest) > 2:
        parts.insert(0, rest[-2:])
        rest = rest[:-2]
    if rest:
        parts.insert(0, rest)
    return ','.join(parts) + ',' + last3


@register.filter
def inr(value):
    """Format a number/Decimal as ₹ with Indian lakh/crore comma grouping. Drops .00 for whole amounts."""
    try:
        d = Decimal(str(value))
    except (InvalidOperation, TypeError):
        return value
    negative = d < 0
    d = abs(d).quantize(Decimal('0.01'))
    int_part, dec_part = str(d).split('.')
    formatted = _group_indian(int_part)
    if dec_part != '00':
        formatted += '.' + dec_part
    return ('-' if negative else '') + formatted
