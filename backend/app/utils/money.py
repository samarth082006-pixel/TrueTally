import re
from decimal import Decimal, InvalidOperation

_AMOUNT = re.compile(r"(?<![\w.,/-])(?:₹|rs\.?|inr|usd|eur|gbp|\$|€|£)?\s*(\d{1,3}(?:,\d{2,3})+(?:\.\d{1,2})?|\d+(?:\.\d{1,2})?)(?![\d%])(?!\s*%)", re.I)
_SYMBOLS = [("INR", r"₹|(?<![a-z])rs\.?(?![a-z])|(?<![a-z])inr(?![a-z])|rupees?"), ("EUR", r"€|(?<![a-z])eur(?![a-z])"),
            ("GBP", r"£|(?<![a-z])gbp(?![a-z])"), ("USD", r"(?<![a-z])us\$|(?<![a-z])usd(?![a-z])|\$")]
NAMES = {"INR": "₹", "USD": "$", "EUR": "€", "GBP": "£"}


def to_decimal(s) -> Decimal | None:
    try:
        d = Decimal(str(s).replace(",", "").strip())
        return d if d.is_finite() and 0 <= d < Decimal("1e11") else None
    except InvalidOperation:
        return None


def find_amounts(text: str) -> list[Decimal]:
    return [d for m in _AMOUNT.finditer(text) if (d := to_decimal(m.group(1))) is not None]


def find_currency(text: str) -> tuple[str, str] | None:
    """(code, matched text) for the currency marker written in the document."""
    for code, rx in _SYMBOLS:
        if m := re.search(rx, text, re.I):
            return code, m.group(0)
    return None


def indian_group(whole: str) -> str:
    if len(whole) <= 3:
        return whole
    head, tail = whole[:-3], whole[-3:]
    parts: list[str] = []
    while len(head) > 2:
        parts.insert(0, head[-2:])
        head = head[:-2]
    return ",".join(([head] if head else []) + parts + [tail])


def fmt(amount, currency: str) -> str:
    d = Decimal(str(amount)).quantize(Decimal("0.01"))
    whole, frac = f"{d:f}".split(".")
    grouped = indian_group(whole) if currency == "INR" else f"{int(whole):,}"
    return f"{NAMES.get(currency, currency + ' ')}{grouped}" + ("" if frac == "00" else f".{frac}")
