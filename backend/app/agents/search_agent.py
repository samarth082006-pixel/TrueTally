"""Purchase Search Agent: question -> validated criteria. It never sees records and never writes SQL."""
import re
from datetime import date

from app.agents import llm, prompts
from app.agents.grounding import norm, squash
from app.agents.policy_agent import _NUM, _number
from app.schemas.agents import DateFilter, SearchCriteria
from app.schemas.api import CATEGORIES
from app.utils.dates import _M, MONTHS

STOP = set("""a an the i me my mine we our you your it its is are was were be been do does did done have has had can could should would
will which what when where who whom whose how why that this these those there here of in on at to for from with by as and or not any all
some every each show find get give list tell see look search display fetch need want know help please purchase purchases purchased
bought buy buying product products item items thing things stuff order orders ordered ones one invoice invoices receipt receipts bill
bills document documents warranty warranties guarantee guarantees covered cover coverage expire expires expiring expired expiry end ends
ending soon still within under valid active left return returns returned returnable replace replacement replacements refund period window
deadline deadlines reminder reminders due upcoming spend spent spending cost costs paid pay price total amount much many money number
count year month week day days months years weeks today yesterday tomorrow last next previous past recent recently latest newest oldest
earliest first most least expensive cheapest costliest highest lowest over above below less than more between before after since until
during up about around subscription subscriptions subscribed renew renews renewal renewals renewing maintenance only just also currently
now rupees rs inr usd own owned record records history file files copy original store shop merchant seller ever anything something
everything them they their his her out so far claim check worth value using use eligible open run running
send sent sending back bring take exchange gear""".split()) | set(MONTHS)
CATEGORY_WORDS = {"electronics": "Electronics", "electronic": "Electronics", "gadgets": "Electronics", "gadget": "Electronics",
                  "appliances": "Appliances", "appliance": "Appliances", "furniture": "Home & Furniture", "fashion": "Fashion",
                  "clothes": "Fashion", "clothing": "Fashion", "beauty": "Beauty & Health", "health": "Beauty & Health",
                  "sports": "Sports & Outdoors", "outdoors": "Sports & Outdoors", "books": "Books & Stationery",
                  "stationery": "Books & Stationery", "groceries": "Groceries", "grocery": "Groceries", "toys": "Toys & Baby",
                  "baby": "Toys & Baby", "automotive": "Automotive"}


def find_period(q: str, today: date) -> DateFilter | None:
    if m := re.search(r"\b(last|next|this|previous|past|coming)\s+(week|month|year)\b", q):
        which = {"previous": "last", "past": "last", "coming": "next"}.get(m.group(1), m.group(1))
        return DateFilter(preset=f"{which}_{m.group(2)}")  # type: ignore[arg-type]
    if m := re.search(rf"\b(last|past|previous|next|within|in|coming)\s+(?:the\s+)?(?:last\s+|next\s+)?{_NUM}\s+(day|week|month|year)s?\b", q):
        n = _number(m.group(2)) * {"day": 1, "week": 7, "month": 30, "year": 365}[m.group(3)]
        back = m.group(1) in ("last", "past", "previous") or "last" in m.group(0)
        return DateFilter(preset="last_n_days" if back else "next_n_days", n=max(1, n))
    for w in ("today", "yesterday", "tomorrow"):
        if re.search(rf"\b{w}\b", q):
            return DateFilter(preset=w)  # type: ignore[arg-type]
    if m := re.search(rf"\b(?:in|during|from|of|by|before)\s+({_M})\b\s*(\d{{4}})?", q):
        month = MONTHS[m.group(1)]
        if m.group(2):
            year = int(m.group(2))
        elif re.search(r"expir|due|renew|deadline|\bend", q):
            year = today.year + (month < today.month)
        else:
            year = today.year - (month > today.month)
        return DateFilter(preset="month", year=year, month=month)
    if m := re.search(r"\b(?:in|during|from|of|for)\s+((?:19|20)\d{2})\b", q):
        return DateFilter(preset="year", year=int(m.group(1)))
    return None


_PRICE = r"(?:₹|rs\.?|inr|\$|€|£)?\s*(\d[\d,]*(?:\.\d+)?)\s*(k|lakh)?\b(?!\s*(?:day|week|month|year))"


def find_prices(q: str) -> tuple[float | None, float | None]:
    def val(a, b):
        return float(a.replace(",", "")) * {"k": 1e3, "lakh": 1e5}.get(b or "", 1)
    if m := re.search(rf"\bbetween\s+{_PRICE}\s+(?:and|to)\s+{_PRICE}", q):
        return val(m.group(1), m.group(2)), val(m.group(3), m.group(4))
    lo = re.search(rf"\b(?:over|above|more than|greater than|at least)\s+{_PRICE}", q)
    hi = re.search(rf"\b(?:under|below|less than|cheaper than|at most|up to)\s+{_PRICE}", q)
    return (val(*lo.groups()) if lo else None), (val(*hi.groups()) if hi else None)


def rules(question: str, today: date, merchants: list[str]) -> SearchCriteria:
    q = " ".join(question.lower().split())
    c = SearchCriteria(date=find_period(q, today))
    c.price_min, c.price_max = find_prices(q)

    if re.search(r"\bsubscri|\brenew", q):
        c.intent = "subscriptions"
    elif re.search(r"warrant|guarantee", q) and not re.search(r"invoice|receipt|document", q):
        c.intent = "warranties"
    elif re.search(r"\breturn(?!ed)|refund|replace|exchange|\b(send|bring|take)\b.{0,20}\bback\b", q):
        c.intent = "returns"
    elif re.search(r"deadline|reminder|\bdue\b|maintenance", q):
        c.intent = "reminders"
    elif re.search(r"how much|spen[dt]|total (cost|value|amount)", q):
        c.intent = "spend_total"
    elif re.search(r"how many|number of|\bcount\b", q):
        c.intent = "count"
    elif re.search(r"invoice|receipt|\bbill\b|document", q):
        c.intent = "find_document"

    if c.intent in ("warranties", "returns"):
        if re.search(r"expired|\bover\b|lapsed|missed|ended|ran out", q):
            c.state = "expired"
        elif re.search(r"expir|\bend|soon|due|deadline|run(s|ning)? out", q):
            c.state = "expiring"
        elif re.search(r"still|active|valid|within|under|left|can i|covered|open|eligible", q):
            c.state = "active"

    if re.search(r"most expensive|costliest|highest|priciest", q):
        c.sort = "price_high"
    elif re.search(r"cheapest|lowest|least expensive", q):
        c.sort = "price_low"
    elif re.search(r"oldest|earliest|\bfirst\b", q):
        c.sort = "oldest"
    if re.search(r"most expensive|costliest|cheapest|priciest|least expensive|(latest|newest|oldest|last) (purchase|order|thing)\b", q):
        c.limit = 1

    for m in sorted(merchants, key=len, reverse=True):
        if norm(m) and f" {norm(m)} " in f" {norm(q)} ":
            c.merchant = m
            break
    else:
        for m in re.finditer(r"\b(?:from|at)\s+(?:the\s+)?([a-z][\w&.'-]*(?:\s+[a-z][\w&.'-]*){0,2})", q):
            words: list[str] = []
            for w in m.group(1).split():
                if w.strip(".'") in STOP:
                    break
                words.append(w.strip("."))
            if words:
                c.merchant = " ".join(words)
                break
    used = set(norm(c.merchant or "").split())
    for w, cat in CATEGORY_WORDS.items():
        if re.search(rf"\b{w}\b", q):
            c.category = cat
            used.add(w)
            break
    c.terms = [w for w in dict.fromkeys(re.findall(r"[a-z][a-z0-9+-]+", q.replace("'s", "")))
               if w not in STOP and w not in used][:6]
    return c


def _stem(w: str) -> str:
    return w[:-1] if len(w) > 3 and w.endswith("s") else w


def validate(x: SearchCriteria, base: SearchCriteria, question: str) -> SearchCriteria:
    """Everything the model adds must be traceable to the words of the question."""
    q = norm(question)
    words = {_stem(w) for w in re.findall(r"[a-z0-9+-]+", q)}
    terms = [w for t in x.terms for w in re.findall(r"[a-z0-9+-]+", t.lower()) if _stem(w) in words and w not in STOP]
    used = set(norm(base.merchant or "").split()) | {w for w, cat in CATEGORY_WORDS.items() if cat == base.category}
    out = base.model_copy()
    # The rules read dates, prices, merchants and categories exactly, so those stay theirs.
    out.terms = [t for t in dict.fromkeys(terms) if t not in used][:6] or base.terms
    if out.merchant is None and x.merchant and squash(x.merchant) in squash(question):
        name = norm(x.merchant)
        if re.search(rf"\b(from|at|by)\s+(the\s+)?{re.escape(name)}\b", q):
            out.merchant = x.merchant
            out.terms = [t for t in out.terms if t not in name.split()]
    if base.intent == "find_purchases":  # rules saw no specific intent word
        out.intent = x.intent
        personal = re.search(r"\b(i|my|me|mine|we|our)\b|bought|purchas|order", q)
        if x.intent == "unsupported" and personal and (out.terms or out.category or out.merchant or out.date):
            out.intent = "find_purchases"
    if out.state == "any" and out.intent in ("warranties", "returns"):
        out.state = x.state
    return out


def off_topic(c: SearchCriteria, question: str) -> bool:
    """Rules-only guard: nothing in the question ties it to purchases."""
    return c.intent == "find_purchases" and not (c.category or c.merchant or c.date or c.price_min or c.price_max) \
        and not re.search(r"\b(i|my|me|mine|we|our)\b|bought|buy|purchas|order|own|show|find|list", question.lower()) \
        and len(c.terms) > 1


async def run(question: str, today: date, merchants: list[str]) -> tuple[SearchCriteria, str, str | None]:
    base = rules(question, today, merchants)
    try:
        raw = await llm.complete(prompts.SEARCH.replace("CATEGORIES", ", ".join(CATEGORIES)),
                                 f"<question>{question}</question>", SearchCriteria, max_tokens=500)
        return validate(raw, base, question), "model", None
    except llm.LLMUnavailable as e:
        if off_topic(base, question):
            base.intent = "unsupported"
        return base, "rules", str(e)
