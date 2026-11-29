"""All date arithmetic lives here. No model output reaches a timestamp without it."""
import re
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from dateutil.relativedelta import relativedelta

MONTHS = {m: i for i, names in enumerate(
    ["jan january", "feb february", "mar march", "apr april", "may", "jun june", "jul july",
     "aug august", "sep sept september", "oct october", "nov november", "dec december"], 1) for m in names.split()}
_M = "|".join(sorted(MONTHS, key=len, reverse=True))
_PATTERNS = [
    (re.compile(r"(?<!\d)(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})(?!\d)"), "ymd"),
    (re.compile(r"(?<!\d)(\d{1,2})[-/.](\d{1,2})[-/.](\d{4}|\d{2})(?!\d)"), "dmy"),
    (re.compile(rf"(?<!\d)(\d{{1,2}})(?:st|nd|rd|th)?[\s\-/,.]*({_M})[\s\-/,.']*(\d{{4}}|\d{{2}})(?!\d)", re.I), "dMy"),
    (re.compile(rf"(?<![a-z])({_M})[\s\-/.]*(\d{{1,2}})(?:st|nd|rd|th)?[\s,\-/.]+(\d{{4}})(?!\d)", re.I), "Mdy"),
]


def find_dates(text: str) -> list[tuple[date, bool]]:
    """Dates in reading order, each with whether day/month order is ambiguous."""
    found: list[tuple[int, date, bool]] = []
    for rx, kind in _PATTERNS:
        for m in rx.finditer(text):
            a, b, c = m.groups()
            ambiguous = False
            try:
                if kind == "ymd":
                    d = date(int(a), int(b), int(c))
                elif kind == "dmy":
                    year = int(c) + 2000 if len(c) == 2 else int(c)
                    day, month = int(a), int(b)
                    if month > 12:
                        day, month = month, day
                    ambiguous = day <= 12 and month <= 12 and day != month
                    d = date(year, month, day)
                elif kind == "dMy":
                    d = date(int(c) + 2000 if len(c) == 2 else int(c), MONTHS[b.lower()], int(a))
                else:
                    d = date(int(c), MONTHS[a.lower()], int(b))
            except ValueError:
                continue
            if 1990 <= d.year <= 2100:
                found.append((m.start(), d, ambiguous))
    found.sort(key=lambda x: x[0])
    return [(d, amb) for _, d, amb in found]


def zone(tz: str) -> ZoneInfo:
    try:
        return ZoneInfo(tz)
    except Exception:
        return ZoneInfo("UTC")


def today(tz: str) -> date:
    return datetime.now(zone(tz)).date()


def due_at(day: date, tz: str) -> str:
    """Last second of that calendar day where the user lives, as UTC."""
    return datetime.combine(day, time(23, 59, 59), zone(tz)).astimezone(UTC).isoformat()


def add_months(day: date, months: int) -> date:
    return day + relativedelta(months=months)


def add_days(day: date, days: int) -> date:
    return day + timedelta(days=days)


CYCLE_MONTHS = {"monthly": 1, "quarterly": 3, "yearly": 12}


def roll_renewal(anchor: date, cycle: str, on_or_after: date) -> date:
    """First renewal on/after a day, counted from the anchor so 31 Jan does not drift to the 28th."""
    if anchor >= on_or_after:
        return anchor
    if cycle == "weekly":
        return anchor + timedelta(days=-(-(on_or_after - anchor).days // 7) * 7)
    step = CYCLE_MONTHS[cycle]
    months = (on_or_after.year - anchor.year) * 12 + on_or_after.month - anchor.month
    n = max(0, months // step - 1)
    while add_months(anchor, n * step) < on_or_after:
        n += 1
    return add_months(anchor, n * step)


def next_interval(start: date, months: int, on_or_after: date) -> date:
    n = 1
    while add_months(start, n * months) < on_or_after:
        n += 1
    return add_months(start, n * months)


def month_range(year: int, month: int) -> tuple[date, date]:
    start = date(year, month, 1)
    return start, add_months(start, 1) - timedelta(days=1)


def resolve_range(preset: str, t: date, n: int | None = None, year: int | None = None, month: int | None = None):
    """Named period -> inclusive (start, end)."""
    monday = t - timedelta(days=t.weekday())
    if preset in ("today", "yesterday", "tomorrow"):
        d = t + timedelta(days={"today": 0, "yesterday": -1, "tomorrow": 1}[preset])
        return d, d
    if preset in ("last_week", "this_week", "next_week"):
        s = monday + timedelta(weeks={"last_week": -1, "this_week": 0, "next_week": 1}[preset])
        return s, s + timedelta(days=6)
    if preset in ("last_month", "this_month", "next_month"):
        s = add_months(t.replace(day=1), {"last_month": -1, "this_month": 0, "next_month": 1}[preset])
        return month_range(s.year, s.month)
    if preset in ("last_year", "this_year", "next_year"):
        y = t.year + {"last_year": -1, "this_year": 0, "next_year": 1}[preset]
        return date(y, 1, 1), date(y, 12, 31)
    if preset == "last_n_days":
        return t - timedelta(days=min(n or 30, 36500)), t
    if preset == "next_n_days":
        return t, t + timedelta(days=min(n or 30, 36500))
    if preset == "year" and year:
        return date(year, 1, 1), date(year, 12, 31)
    if preset == "month" and year and month:
        return month_range(year, month)
    return None
