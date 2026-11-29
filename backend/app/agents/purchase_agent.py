"""Purchase Intelligence Agent: document text -> grounded purchase fields."""
import re
from datetime import date, timedelta

from app.agents import llm, prompts
from app.agents.grounding import NOT_FOUND, capped, check_amount, check_date, check_text, drop, lines_of, squash
from app.schemas.agents import Extracted, PurchaseExtraction
from app.schemas.api import CATEGORIES
from app.utils.dates import find_dates
from app.utils.money import find_amounts, find_currency

KEYWORDS = {
    "Electronics": "laptop notebook headphone headphones earbuds earphone earphones phone smartphone mobile tablet camera monitor smartwatch "
                   "watch charger keyboard mouse speaker television tv router ssd printer console powerbank usb bluetooth",
    "Appliances": "refrigerator fridge washing microwave oven mixer grinder dishwasher vacuum purifier conditioner geyser kettle toaster iron fan heater",
    "Home & Furniture": "sofa chair table desk mattress bed lamp curtain shelf cookware bedsheet pillow",
    "Fashion": "shirt jeans shoes sneakers jacket dress saree kurta trousers sandals handbag wallet belt",
    "Beauty & Health": "shampoo cream lotion serum perfume trimmer medicine vitamin toothbrush",
    "Sports & Outdoors": "bicycle cycle racket football cricket dumbbell treadmill yoga tent",
    "Books & Stationery": "book notebook-paper novel pen stationery textbook",
    "Groceries": "rice milk bread vegetables fruit atta dal oil sugar",
    "Toys & Baby": "toy doll lego stroller diaper puzzle",
    "Automotive": "tyre helmet battery-car engine car-wash lubricant",
}

_LABEL_DATE = re.compile(r"(invoice|order|bill|purchase|receipt|sale|transaction)?\s*\bdate\b|dated|ordered on|purchased on|order placed", re.I)
_BAD_DATE = re.compile(r"due|deliver|ship|expir|valid|return|warrant|until|before|birth|print", re.I)
_TOTAL = [
    re.compile(
        r"grand\s*total|total\s*paid|amount\s*paid|net\s*payable|"
        r"amount\s*payable|total\s*payable|total\s*due|order\s*total|invoice\s*total|balance\s*paid|total\s*amount|net\s*amount", re.I),
    re.compile(r"(?<!sub)(?<!sub )(?<!sub-)\btotal\b", re.I),
]
_NOT_TOTAL = re.compile(r"sub\s*-?\s*total|total\s*(tax|gst|discount|savings|items|qty|quantity|mrp)|you saved", re.I)
_INVOICE = re.compile(r"\b(?:tax\s+)?(invoice|bill|receipt|order|transaction|txn)\s*(?:no\.?|num(?:ber)?|id|#)\s*[:.#\-]*\s*([A-Z0-9][A-Z0-9\-/]{2,30})", re.I)
_MERCHANT = re.compile(r"^(?:sold\s+by|seller|merchant|store|retailer|billed?\s+from|shop)\s*[:\-]\s*(.+)$", re.I)
_PRODUCT = re.compile(r"^(?:product|item|description|article|item\s+name|product\s+name)\s*[:\-]\s*(.+)$", re.I)
_SKIP_LINE = re.compile(
    r"\b(?:invoice|receipt|bill|order|date|dated|phone\s*(?:no|:)|tel|[csi]?gst\w*|(?:sub)?total|tax|amount|price|qty|quantity|customer|"
    r"address|thank|thanks|www|https?|payment|paid|upi|cash|discount|shipping|delivery|delivered|warranty|guarantee|returns?|"
    r"replacement|refunds?|policy|deposit|serial|rate|hsn|sold by|ship to|page|terms|conditions?|rounding|service|support|pin|email|"
    r"street|road|lane|nagar|floor|avenue|plot|sector|district)\b|@", re.I)
_LINE_PRICE = re.compile(r"(?:₹|rs\.?|inr|\$|€|£)?\s*\d[\d,]*(?:\.\d{1,2})?\s*$", re.I)


def categorise(name: str) -> str | None:
    words = set(re.findall(r"[a-z]+", name.lower()))
    words |= {w[:-1] for w in words if w.endswith("s")}
    best = max(KEYWORDS, key=lambda c: len(words & set(KEYWORDS[c].split())))
    return best if words & set(KEYWORDS[best].split()) else None


def rules(text: str) -> PurchaseExtraction:
    """Used when no model is reachable, and as a cross-check on the model's total."""
    out, lines = PurchaseExtraction(), lines_of(text)

    def put(field, value, conf, evidence, note=None):
        setattr(out, field, Extracted(value=value, confidence=conf, evidence=evidence, note=note))

    for rx, conf in zip(_TOTAL, (0.9, 0.8), strict=True):
        hits = [ln for ln in lines if rx.search(ln) and not _NOT_TOTAL.search(ln) and find_amounts(ln)]
        if hits:
            put("total_amount", float(find_amounts(hits[-1])[-1]), conf, hits[-1])
            break
    for field, rx in (("subtotal", r"sub\s*-?\s*total"), ("tax", r"\b(gst|cgst|sgst|igst|tax|vat)\b"), ("discount", r"discount|coupon|you saved")):
        for ln in lines:
            if re.search(rx, ln, re.I) and not re.search(r"gstin|tax invoice|incl", ln, re.I) and (a := find_amounts(ln)):
                put(field, float(a[-1]), 0.75, ln)
                break

    dated = [(ln, *d) for ln in lines for d in find_dates(ln)[:1]]
    pick = next((x for x in dated if _LABEL_DATE.search(x[0]) and not _BAD_DATE.search(x[0])), None)
    if pick:
        put("purchase_date", pick[1].isoformat(), 0.88, pick[0])
    else:
        plain = [x for x in dated if not _BAD_DATE.search(x[0])]
        if len({x[1] for x in plain}) == 1:
            put("purchase_date", plain[0][1].isoformat(), 0.6, plain[0][0], "The only unlabelled date on the document")

    for ln in lines:
        if (m := _INVOICE.search(ln)) and re.search(r"\d", m.group(2)):
            put("invoice_number", m.group(2).rstrip("-/"), 0.88, ln)
            break

    for ln in lines:
        if m := _MERCHANT.match(ln):
            put("merchant", re.split(r"\s{2,}", m.group(1))[0].strip(" .,"), 0.88, ln)
            break
    else:
        for ln in lines[:4]:
            first = re.split(r"\s{2,}", ln)[0]
            if re.search(r"[A-Za-z]{3}", first) and not _SKIP_LINE.search(first) and not find_dates(first):
                put("merchant", first.strip(" .,*"), 0.55, ln, "Taken from the top of the document")
                break

    for ln in lines:
        if (m := _PRODUCT.match(ln)) and re.search(r"[A-Za-z]{3}", m.group(1)):
            put("product_name", re.split(r"\s{2,}", m.group(1))[0].strip(), 0.85, ln)
            break
    else:
        merchant = squash(str(out.merchant.value or ""))
        items = []
        for ln in lines:
            name = re.split(r"\s{2,}", ln)[0]
            name = re.sub(r"^\d{1,2}[.)]?\s+(?=[A-Za-z])", "", name)
            name = re.sub(r"\s+(?:₹|rs\.?|inr|\$)?\s*[\d,]+(?:\.\d{1,2})?$", "", name, flags=re.I).strip()
            end = _LINE_PRICE.search(ln)  # a line item ends in its price
            amounts = [a for a in (find_amounts(end.group(0)) if end else []) if a >= 1]
            if re.search(r"[A-Za-z]{3}", name) and not _SKIP_LINE.search(ln) and squash(name) != merchant \
                    and not find_dates(ln) and (amounts or categorise(name)):
                items.append((max(amounts, default=0), categorise(name) is not None, name, ln))
        if items:
            best = max(items, key=lambda i: (i[0], i[1]))
            put("product_name", best[2], 0.65, best[3], "Highest-priced line item" if len(items) > 1 else None)

    if c := find_currency(text):
        put("currency", c[0], 0.9, next((ln for ln in lines if c[1].lower() in ln.lower()), c[1]))
    if out.product_name.value and (cat := categorise(str(out.product_name.value))):
        put("category", cat, 0.7, out.product_name.evidence)
    return out


def validate(x: PurchaseExtraction, text: str, today: date) -> PurchaseExtraction:
    out = PurchaseExtraction(
        merchant=check_text(x.merchant, text), product_name=check_text(x.product_name, text),
        invoice_number=check_text(x.invoice_number, text),
        purchase_date=check_date(x.purchase_date, text, today + timedelta(days=1)),
        total_amount=check_amount(x.total_amount, text), subtotal=check_amount(x.subtotal, text),
        tax=check_amount(x.tax, text), discount=check_amount(x.discount, text))
    if out.purchase_date.evidence and re.search(r"warrant|expir|valid|return by|due date|until", out.purchase_date.evidence, re.I):
        out.purchase_date = drop("Removed: that date belongs to a deadline, not the purchase")
    printed = find_currency(text)
    out.currency = Extracted(value=printed[0], confidence=0.9, evidence=printed[1]) if printed else drop("No currency printed. Check this")
    product = str(out.product_name.value or "")
    cat = x.category.value if x.category.value in CATEGORIES else categorise(product)
    out.category = Extracted(value=cat, confidence=min(x.category.confidence or 0.6, 0.7), evidence=out.product_name.evidence,
                             note="Inferred from the product name") if cat and product else drop(NOT_FOUND)
    return out


async def run(text: str, today: date, image_url: str | None = None) -> tuple[PurchaseExtraction, str, list[str], str | None]:
    """Returns (fields, engine, warnings, llm error)."""
    warnings: list[str] = []
    baseline = validate(rules(text), text, today)
    error = None
    try:
        raw = await llm.complete(prompts.PURCHASE.replace("CATEGORIES", ", ".join(CATEGORIES)),
                                 f"<document>\n{text[:9000]}\n</document>", PurchaseExtraction, image_url)
        out, engine = validate(raw, text, today), "model"
        for name in PurchaseExtraction.model_fields:
            mine, rule = getattr(out, name), getattr(baseline, name)
            if mine.value is None and rule.value is not None and rule.confidence >= 0.8:
                setattr(out, name, capped(rule, 0.75, "Found by pattern matching, not by the model"))
        rt, mt = baseline.total_amount, out.total_amount
        if rt.value is not None and mt.value is not None and rt.confidence >= 0.8 and rt.value != mt.value:
            # A labelled total line outranks the model's choice.
            warnings.append("Two possible totals were found. Check the amount against the document.")
            out.total_amount = capped(rt, 0.5, "The model read a different total")
    except llm.LLMUnavailable as e:
        out, engine, error = baseline, "rules", str(e)
    if out.total_amount.value is not None and out.subtotal.value is not None:
        expect = out.subtotal.value + (out.tax.value or 0) - (out.discount.value or 0)
        if out.total_amount.value > expect * 1.6 + 1:
            warnings.append("The total is much larger than the subtotal. Check the amount.")
            out.total_amount = capped(out.total_amount, 0.5)
    return out, engine, warnings, error
