"""Policy Intelligence Agent: warranty and return terms, only as written."""
import re

from app.agents import llm, prompts
from app.agents.grounding import NOT_FOUND, check_date, check_text, drop, find_line, lines_of
from app.schemas.agents import Extracted, PolicyExtraction
from app.utils.dates import find_dates

_WORDS = {w: i for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve".split())}
_WORDS |= {"fifteen": 15, "twenty": 20, "thirty": 30}
_NUM = r"(\d{1,3}|" + "|".join(_WORDS) + r")"
_MONTHS = re.compile(rf"\b{_NUM}(?:\s*\(\s*\w+\s*\))?\s*[-\s]?\s*(month|mth|year|yr)s?", re.I)
_DAYS = re.compile(rf"\b{_NUM}(?:\s*\(\s*\w+\s*\))?\s*[-\s]?\s*(day|week)s?\b", re.I)
_WARRANTY = re.compile(r"warrant|guarantee", re.I)
_RETURN = re.compile(r"\breturn|refund", re.I)
_REPLACE = re.compile(r"replac|exchange", re.I)
_UPSELL = re.compile(r"extended|optional|available (?:for|at|to)|add[- ]?on|purchase (?:a|an) |protect(?:ion)? plan|upgrade", re.I)
_NEGATED = re.compile(r"\bno\b(?!\s*[.:#])|\bnot\b|without|non[- ]?return|cannot|can't|void|exclud|except", re.I)
_SERVICE = re.compile(r"(service|servicing|maintenance|filter change|descal)\w*[^.\n]{0,40}\bevery\b|\bevery\b[^.\n]{0,30}(service|servicing|maintenance)", re.I)


def _number(s: str) -> int:
    return int(s) if s.isdigit() else _WORDS[s.lower()]


def parse_months(s: str) -> int | None:
    m = _MONTHS.search(s)
    if not m:
        return None
    n = _number(m.group(1)) * (12 if m.group(2).lower() in ("year", "yr") else 1)
    return n if 1 <= n <= 1200 else None


def parse_days(s: str) -> int | None:
    m = _DAYS.search(s)
    if not m:
        return None
    n = _number(m.group(1)) * (7 if m.group(2).lower() == "week" else 1)
    return n if 1 <= n <= 730 else None


def _windows(text: str) -> list[str]:
    """Sentences, also joined across one wrapped line, so '10 days' stays with 'return'."""
    lines = lines_of(text)
    out = []
    for i, ln in enumerate(lines):
        out += [s.strip() for s in re.split(r"(?<=[.;])\s+", ln) if s.strip()]
        if i + 1 < len(lines) and not re.search(r"[.;:]$", ln) and re.search(r"[a-z]$", ln) and re.match(r"[a-z\d]", lines[i + 1]):
            out.append(f"{ln} {lines[i + 1]}")
    return out


def _days_near(sentence: str, topic: re.Pattern) -> int | None:
    """Days belonging to this topic when a sentence covers both return and replacement."""
    other = _REPLACE if topic is _RETURN else _RETURN
    for part in re.split(r",\s*|\band\b|;", sentence):
        if topic.search(part) and (d := parse_days(part)):
            return d
    if topic.search(sentence) and (not other.search(sentence) or len(_DAYS.findall(sentence)) == 1):
        return parse_days(sentence)
    return None


def rules(text: str) -> PolicyExtraction:
    out = PolicyExtraction()

    def put(field, value, conf, evidence):
        if getattr(out, field).value is None:
            setattr(out, field, Extracted(value=value, confidence=conf, evidence=evidence))

    def unclear(msg):
        if msg not in out.ambiguities:
            out.ambiguities.append(msg)

    for s in _windows(text):
        if _WARRANTY.search(s):
            if _UPSELL.search(s):
                unclear("A paid or optional warranty is offered. It is not counted as coverage.")
            elif _NEGATED.search(s) and not parse_months(s):
                if re.search(r"exclud|not cover|void|does not", s, re.I):
                    put("exclusions", s, 0.75, s)
                elif re.search(r"no warranty|without warranty", s, re.I):
                    unclear("The document says no warranty is included.")
            else:
                if m := parse_months(s):
                    put("warranty_months", m, 0.9, s)
                if re.search(r"until|till|valid|expir|ends?\b|up ?to", s, re.I) and (d := find_dates(s)):
                    put("warranty_end", d[-1][0].isoformat(), 0.88, s)
                if m := re.search(r"(manufacturer|brand|seller|store)\w*(?:'s)?\s+(?:limited\s+)?warranty", s, re.I):
                    put("warranty_provider", m.group(1).capitalize(), 0.7, s)
                if re.search(r"cover", s, re.I):
                    put("coverage", s, 0.75, s)
        elif re.search(r"not covered|does not cover|excludes?\b|excluding", s, re.I):
            put("exclusions", s, 0.7, s)
        for topic, days, deadline, name in ((_RETURN, "return_window_days", "return_deadline", "return"),
                                            (_REPLACE, "replacement_window_days", "replacement_deadline", "replacement")):
            if topic.search(s) and not _WARRANTY.search(s):
                if _NEGATED.search(s) and not parse_days(s) and not find_dates(s):
                    if re.search(r"\bno (returns?|refunds?|exchange)|non[- ]?returnable|cannot be returned", s, re.I) and name == "return":
                        unclear("The document says returns are not accepted.")
                    continue
                if d := _days_near(s, topic):
                    put(days, d, 0.9, s)
                if re.search(r"\bby\b|until|till|before|deadline|last date|up ?to|on or before", s, re.I) and (f := find_dates(s)):
                    put(deadline, f[-1][0].isoformat(), 0.9, s)
        if re.search(r"original (packag|box|condition)|unused|with (the )?(tags|invoice|receipt)|bring (this|the) (bill|invoice|receipt)", s, re.I):
            put("conditions", s, 0.75, s)
        if _SERVICE.search(s) and (m := parse_months(s)):
            put("maintenance_interval_months", m, 0.85, s)
    return out


def _quantity(f: Extracted, text: str, parse, topic: re.Pattern | None, reject: re.Pattern | None = None) -> Extracted:
    """The model points at a line; the number is re-read from that line by code."""
    if f.value is None:
        return drop(NOT_FOUND)
    line = find_line(f.evidence, text)
    if line is None or (topic and not topic.search(line)) or (reject and reject.search(line)):
        return drop("Removed: no supporting line in the document")
    got = _days_near(line, topic) if parse is parse_days and topic else parse(line)
    try:
        claimed = int(float(f.value))
    except (TypeError, ValueError):
        return drop("Removed: not a number")
    if got != claimed:
        return drop("Removed: the document doesn't state that length")
    return Extracted(value=got, confidence=min(f.confidence or 0.6, 0.95), evidence=line)


def validate(x: PolicyExtraction, text: str) -> PolicyExtraction:
    out = PolicyExtraction(
        warranty_months=_quantity(x.warranty_months, text, parse_months, _WARRANTY, _UPSELL),
        return_window_days=_quantity(x.return_window_days, text, parse_days, _RETURN),
        replacement_window_days=_quantity(x.replacement_window_days, text, parse_days, _REPLACE),
        maintenance_interval_months=_quantity(x.maintenance_interval_months, text, parse_months, _SERVICE),
        warranty_end=check_date(x.warranty_end, text), return_deadline=check_date(x.return_deadline, text),
        replacement_deadline=check_date(x.replacement_deadline, text),
        **{f: check_text(getattr(x, f), text) for f in ("warranty_provider", "coverage", "exclusions", "conditions")},
        ambiguities=x.ambiguities)
    for f, rx in (("warranty_end", _WARRANTY), ("return_deadline", _RETURN), ("replacement_deadline", _REPLACE)):
        got = getattr(out, f)
        if got.value is not None and not rx.search(got.evidence or ""):
            setattr(out, f, drop("Removed: that date isn't about this deadline"))
    return out


def delivery_based(f: Extracted) -> bool:
    return bool(f.evidence and re.search(r"deliver|receipt of (?:the )?(?:item|goods|product)|receiv", f.evidence, re.I))


async def run(text: str) -> tuple[PolicyExtraction, str, str | None]:
    baseline = validate(rules(text), text)
    if not re.search(r"warrant|guarantee|return|refund|replac|exchange|service|maintenance", text, re.I):
        return baseline, "rules", None  # nothing to interpret, so no model call
    try:
        raw = await llm.complete(prompts.POLICY, f"<document>\n{text[:9000]}\n</document>", PolicyExtraction)
        out = validate(raw, text)
        for name in PolicyExtraction.model_fields:
            if name == "ambiguities":
                out.ambiguities = list(dict.fromkeys(baseline.ambiguities + out.ambiguities))[:6]
            elif getattr(out, name).value is None and getattr(baseline, name).value is not None:
                setattr(out, name, getattr(baseline, name))
        return out, "model", None
    except llm.LLMUnavailable as e:
        return baseline, "rules", str(e)


