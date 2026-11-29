"""Deterministic checks on agent output: a value survives only if the document supports it."""
import re
from datetime import date

from app.schemas.agents import Extracted
from app.utils.dates import find_dates
from app.utils.money import find_amounts, to_decimal


def norm(s: str) -> str:
    return " ".join(re.sub(r"[^\w₹$€£.%/-]+", " ", s.lower()).split())


def squash(s: str) -> str:
    return re.sub(r"[\W_]+", "", s.lower())


def find_line(evidence: str | None, text: str) -> str | None:
    """The document's own line(s) behind a quoted snippet, or None if it was not in the document."""
    if not evidence or len(squash(evidence)) < 2:
        return None
    want = squash(evidence)
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    for ln in lines:
        if want in squash(ln):
            return ln[:300]
    for size in (2, 3, 4):  # snippet wrapped across lines
        for i in range(len(lines) - size + 1):
            if want in squash("".join(lines[i:i + size])):
                return " ".join(lines[i:i + size])[:300]
    return None


def drop(note: str) -> Extracted:
    return Extracted(value=None, confidence=0, note=note)


NOT_FOUND = "Not stated in the document"


def check_text(f: Extracted, text: str) -> Extracted:
    if f.value is None:
        return drop(NOT_FOUND)
    value = str(f.value).strip()
    if len(squash(value)) < 2 or squash(value) not in squash(text):
        # Allow a tidied-up name when every word is in the document.
        words = [w for w in norm(value).split() if len(w) > 1]
        have = set(norm(text).split())
        if not words or not all(w in have for w in words):
            return drop("Removed: not found in the document")
    line = find_line(f.evidence, text) or find_line(value, text)
    if line is None:
        return Extracted(value=value, confidence=min(f.confidence, 0.5), note="No supporting line found")
    return Extracted(value=value, confidence=min(f.confidence or 0.6, 0.97), evidence=line, note=f.note)


def check_amount(f: Extracted, text: str) -> Extracted:
    if f.value is None:
        return drop(NOT_FOUND)
    amount, line = to_decimal(f.value), find_line(f.evidence, text)
    if amount is None or line is None or amount not in find_amounts(line):
        hits = [ln.strip() for ln in text.splitlines() if amount is not None and amount in find_amounts(ln)]
        if not hits:
            return drop("Removed: amount not found in the document")
        line, f = hits[-1], f.model_copy(update={"confidence": min(f.confidence, 0.6)})
    return Extracted(value=float(amount), confidence=min(f.confidence or 0.6, 0.97), evidence=line[:300], note=f.note)


def check_date(f: Extracted, text: str, not_after: date | None = None) -> Extracted:
    if f.value is None:
        return drop(NOT_FOUND)
    line = find_line(f.evidence, text)
    try:
        value = date.fromisoformat(str(f.value)[:10])
    except ValueError:
        parsed = find_dates(str(f.value))
        if not parsed:
            return drop("Removed: not a readable date")
        value = parsed[0][0]
    match = next(((d, a) for d, a in find_dates(line or "") if d == value), None)
    conf = f.confidence or 0.6
    if match is None:
        for ln in text.splitlines():
            match = next(((d, a) for d, a in find_dates(ln) if d == value), None)
            if match:
                line, conf = ln.strip(), min(conf, 0.6)
                break
    if match is None:
        return drop("Removed: date not found in the document")
    if not_after and value > not_after:
        return drop("Removed: that date is in the future")
    note = f.note
    if match[1]:
        conf, note = min(conf, 0.6), "Read as day/month. Check it isn't month/day"
    return Extracted(value=value.isoformat(), confidence=min(conf, 0.97), evidence=(line or "")[:300], note=note)


def lines_of(text: str) -> list[str]:
    return [ln.strip() for ln in text.splitlines() if ln.strip()]


def capped(f: Extracted, limit: float, note: str | None = None) -> Extracted:
    return f.model_copy(update={"confidence": min(f.confidence, limit), "note": note or f.note})


