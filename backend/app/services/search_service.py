"""Runs validated criteria with parameterised filters, then writes the answer from the rows found."""
import re
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal

from app.dependencies import User
from app.schemas.agents import SearchCriteria
from app.services import purchase_service, reminder_service
from app.utils import dates
from app.utils.money import fmt

SYNONYMS = {"phone": ["smartphone", "mobile"], "smartphone": ["phone"], "mobile": ["smartphone", "phone"], "cell": ["smartphone"],
            "watch": ["smartwatch"], "tv": ["television"], "television": ["tv"], "laptop": ["notebook", "macbook", "ultrabook"],
            "computer": ["laptop", "desktop", "pc"], "fridge": ["refrigerator"], "refrigerator": ["fridge"],
            "audio": ["headphone", "earphone", "earbud", "headset", "speaker"],
            "earphone": ["headphone", "earbud"], "headphone": ["earphone", "headset"], "headset": ["headphone"],
            "earbud": ["earphone", "buds"], "washer": ["washing"], "ac": ["conditioner"], "bike": ["bicycle"]}
NOUN = {"warranties": ("warranty", "warranties"), "returns": ("return or replacement period", "return or replacement periods")}


def stem(w: str) -> str:
    return w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w


def term_matches(term: str, p: dict) -> bool:
    hay = " ".join(str(p.get(k) or "") for k in ("product_name", "merchant", "invoice_number", "category"))
    hay = f"{hay} {(p.get('metadata') or {}).get('notes') or ''}".lower()
    t = stem(term.lower())
    return any(re.search(rf"(?<![a-z0-9]){re.escape(x)}", hay) for x in [t, *SYNONYMS.get(t, [])])


def nice(v: date | str | None) -> str:
    day = reminder_service.d(v)
    return f"{day.day} {day:%b %Y}" if day else "an unknown date"


def plural(n: int, one: str, many: str | None = None) -> str:
    return f"{n} {one if n == 1 else many or one + 's'}"


async def merchants(u: User) -> list[str]:
    return (await purchase_service.facets(u))["merchants"]


async def _purchases(u: User, c: SearchCriteria, window) -> list[dict]:
    params: list[tuple[str, str]] = [("user_id", f"eq.{u.id}"), ("select", purchase_service.EMBED), ("limit", "1000")]
    params.append(("order", {"newest": "purchase_date.desc.nullslast", "oldest": "purchase_date.asc.nullslast",
                             "price_high": "purchase_price.desc.nullslast", "price_low": "purchase_price.asc.nullslast"}[c.sort]))
    if c.category:
        params.append(("category", f"eq.{c.category}"))
    if c.merchant:
        params.append(("merchant", "ilike.*" + re.sub(r"[%*_]", " ", c.merchant) + "*"))
    if c.price_min is not None:
        params.append(("purchase_price", f"gte.{c.price_min}"))
    if c.price_max is not None:
        params.append(("purchase_price", f"lte.{c.price_max}"))
    if window:
        params += [("purchase_date", f"gte.{window[0]}"), ("purchase_date", f"lte.{window[1]}")]
    rows = [purchase_service.present(r, u.today) for r in await u.db.select("purchases", params)]
    return [p for p in rows if all(term_matches(t, p) for t in c.terms)]


def evidence(p: dict, kind: str) -> str:
    parts = [f"Bought {nice(p['purchase_date'])}" if p["purchase_date"] else "Purchase date not recorded"]
    if p["merchant"]:
        parts[0] += f" from {p['merchant']}"
    if kind == "warranties" and p["warranty"]:
        end = p["warranty"]["end_date"]
        parts.append(f"Warranty until {nice(end)}" if end else "Warranty end date not recorded")
    if kind == "returns" and p["return_policy"]:
        r = p["return_policy"]
        if r["return_deadline"]:
            parts.append(f"Return by {nice(r['return_deadline'])}")
        if r["replacement_deadline"]:
            parts.append(f"Replace by {nice(r['replacement_deadline'])}")
    if kind == "find_document":
        parts.append(plural(len(p["documents"]), "document") + " on file" if p["documents"] else "No document on file")
    if p["invoice_number"]:
        parts.append(f"Invoice {p['invoice_number']}")
    return ". ".join(parts)


def describe(c: SearchCriteria, window) -> str:
    bits = []
    if c.terms:
        bits.append(f"matching “{' '.join(c.terms)}”")
    if c.category:
        bits.append(f"in {c.category}")
    if c.merchant:
        bits.append(f"from {c.merchant}")
    if c.price_min is not None and c.price_max is not None:
        bits.append(f"priced {c.price_min:,.0f} to {c.price_max:,.0f}")
    elif c.price_min is not None:
        bits.append(f"priced {c.price_min:,.0f} or more")
    elif c.price_max is not None:
        bits.append(f"priced {c.price_max:,.0f} or less")
    if window:
        bits.append(f"on {nice(window[0])}" if window[0] == window[1] else f"between {nice(window[0])} and {nice(window[1])}")
    return " ".join(bits)


def totals(rows: list[dict]) -> tuple[dict[str, Decimal], int]:
    sums: dict[str, Decimal] = defaultdict(Decimal)
    missing = 0
    for p in rows:
        if p["purchase_price"] is None:
            missing += 1
        else:
            sums[p["currency"]] += Decimal(str(p["purchase_price"]))
    return dict(sums), missing


def deadline_days(p: dict, kind: str) -> list[date]:
    src = p["warranty"] if kind == "warranties" else p["return_policy"]
    keys = ("end_date",) if kind == "warranties" else ("return_deadline", "replacement_deadline")
    return [reminder_service.d(src[k]) for k in keys if src and src.get(k)]


def join(*parts: str) -> str:
    return " ".join(x for x in parts if x)


async def run(u: User, c: SearchCriteria) -> dict:
    t = u.today
    window = dates.resolve_range(c.date.preset, t, c.date.n, c.date.year, c.date.month) if c.date else None
    scope = describe(c, window)

    def done(answer: str, rows=(), subscriptions=(), reminders=()):
        items = [{**p, "evidence": evidence(p, c.intent)} for p in list(rows)[:c.limit]]
        return {"intent": c.intent, "criteria": scope, "window": [str(x) for x in window] if window else None, "answer": answer,
                "purchases": items, "subscriptions": list(subscriptions)[:c.limit], "reminders": list(reminders)[:c.limit],
                "total_matches": len(rows) + len(subscriptions) + len(reminders)}

    if c.intent == "unsupported":
        return done("I can only answer questions about your own purchases, warranties, return deadlines, documents and subscriptions.")

    if c.intent == "subscriptions":
        subs = await u.db.select("subscriptions", {"user_id": f"eq.{u.id}", "status": "eq.active", "order": "next_renewal.asc"})
        subs = [s for s in subs if all(stem(x) in s["service_name"].lower() for x in c.terms)
                and (not window or window[0] <= reminder_service.d(s["next_renewal"]) <= window[1])]
        if not subs:
            return done(join("No active subscriptions", scope, "are in your records."))
        listing = ", ".join(f"{s['service_name']} ({fmt(s['amount'], s['currency'])}, renews {nice(s['next_renewal'])})" for s in subs[:8])
        return done(join(plural(len(subs), "active subscription"), scope) + f": {listing}.", subscriptions=subs)

    if c.intent == "reminders":
        rem = await reminder_service.list_reminders(u.db, t, "pending")
        rem = [r for r in rem if all(stem(x) in r["title"].lower() for x in c.terms)
               and (window[0] <= reminder_service.d(r["due_date"]) <= window[1] if window else r["days_left"] >= 0)]
        if not rem:
            return done(join("No open deadlines", scope, "are in your records."))
        return done(f"{plural(len(rem), 'open deadline')}: " + "; ".join(f"{r['title']} on {nice(r['due_date'])}" for r in rem[:8]) + ".", reminders=rem)

    if c.intent in NOUN:
        one, many = NOUN[c.intent]
        rows = await _purchases(u, c, None)
        dated = [p for p in rows if deadline_days(p, c.intent)]
        specific = bool(c.terms) and c.state == "any" and not window  # "is my laptop under warranty": show it whatever its state
        have = dated if specific or c.state == "expired" else [p for p in dated if p["status"] == "active"]
        w = window or ((t, t + timedelta(days=30)) if c.state == "expiring" else None)
        if c.state == "expired":
            hits = [p for p in have if max(deadline_days(p, c.intent)) < t and (not w or any(w[0] <= x <= w[1] for x in deadline_days(p, c.intent)))]
        elif w:
            hits = [p for p in have if any(w[0] <= x <= w[1] for x in deadline_days(p, c.intent))]
        elif specific:
            hits = have
        else:
            hits = [p for p in have if max(deadline_days(p, c.intent)) >= t]
        hits.sort(key=lambda p: min(deadline_days(p, c.intent)))
        when = f"between {nice(w[0])} and {nice(w[1])}" if w else ""
        if not hits:
            if rows and not dated:
                return done(f"I found {plural(len(rows), 'matching purchase')}, but no {one} is recorded for {'it' if len(rows) == 1 else 'them'}.", rows)
            what = "that ended" if c.state == "expired" else "ending" if w else "still open" if not specific else "on record"
            return done(join("None of your purchases", describe(c, None), f"has a {one}", what, when) + ".")

        def phrase(p):
            ds = deadline_days(p, c.intent)
            x = min([y for y in ds if w and w[0] <= y <= w[1]] or [y for y in ds if y >= t] or ds)
            return f"{p['product_name']} ({'ended' if x < t else 'ends'} {nice(x)})"
        verb = "ended" if c.state == "expired" else "ending" if w else "on record" if specific else "still open"
        unknown = len(rows) - len(dated)
        tail = f" {plural(unknown, 'other purchase has', 'other purchases have')} no {one} recorded." if unknown and not c.terms else ""
        return done(join(plural(len(hits), one, many), verb, when) + ": " + ", ".join(phrase(p) for p in hits[:6]) + "." + tail, hits)

    rows = await _purchases(u, c, window)
    if not rows:
        return done(join("No purchases", scope, "are in your records."))

    if c.intent == "spend_total":
        counted = [p for p in rows if p["status"] != "returned"]
        sums, missing = totals(counted)
        extra = (f" {plural(missing, 'purchase has', 'purchases have')} no price recorded." if missing else "") + \
                (f" {plural(len(rows) - len(counted), 'returned purchase')} left out." if len(counted) < len(rows) else "")
        if not sums:
            return done(join("No prices are recorded for", plural(len(rows), "purchase"), scope) + "." + extra, rows)
        money = " and ".join(fmt(v, k) for k, v in sums.items())
        return done(join(f"{money} spent across {plural(len(counted), 'purchase')}", scope) + "." + extra, counted)
    if c.intent == "count":
        return done(join(plural(len(rows), "purchase"), scope) + ".", rows)
    if c.intent == "find_document":
        having = [p for p in rows if p["documents"]]
        if not having:
            return done(f"I found {plural(len(rows), 'matching purchase')}, but no document is stored for {'it' if len(rows) == 1 else 'them'}.", rows)
        return done(f"Found documents for {plural(len(having), 'purchase')}: {', '.join(p['product_name'] for p in having[:5])}.", having)

    def line(p):
        price = f", {fmt(p['purchase_price'], p['currency'])}" if p["purchase_price"] is not None else ""
        return f"{p['product_name']} ({nice(p['purchase_date']) if p['purchase_date'] else 'date not recorded'}{price})"
    if len(rows) == 1 or c.limit == 1:
        return done(line(rows[0]) + (f", from {rows[0]['merchant']}." if rows[0]["merchant"] else "."), rows[:1])
    more = f" and {len(rows) - 5} more" if len(rows) > 5 else ""
    return done(join(plural(len(rows), "purchase"), scope) + ": " + ", ".join(line(p) for p in rows[:5]) + f"{more}.", rows)
