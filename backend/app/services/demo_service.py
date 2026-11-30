"""Fictional records, flagged is_demo, dated relative to today so they always line up."""
import io
from datetime import date, timedelta
from uuid import uuid4

from app.dependencies import User
from app.schemas.api import PurchaseIn, ReturnPolicyIn, WarrantyIn
from app.services import purchase_service, reminder_service, storage_service
from app.utils import dates
from app.utils.errors import ApiError
from app.utils.money import fmt


def invoice_pdf(rows: list[tuple[str, str]], merchant: str, product: str, price: float, notes: list[str]) -> bytes:
    from reportlab.lib.pagesizes import A5
    from reportlab.pdfgen.canvas import Canvas
    buf = io.BytesIO()
    c = Canvas(buf, pagesize=A5)
    w, y = A5[0], A5[1] - 50
    c.setFont("Helvetica-Bold", 15)
    c.drawString(36, y, merchant)
    c.setFont("Helvetica", 8)
    c.drawString(36, y - 14, "SAMPLE: fictional demo invoice")
    c.setFont("Helvetica", 10)
    y -= 44
    for k, v in rows:
        c.drawString(36, y, f"{k}: {v}")
        y -= 16
    c.line(36, y, w - 36, y)
    y -= 20
    c.drawString(36, y, f"Product: {product}")
    y -= 18
    c.setFont("Helvetica-Bold", 10)
    c.drawString(36, y, "Grand Total: " + fmt(price, "INR").replace("₹", "Rs. "))
    c.setFont("Helvetica", 9)
    y -= 30
    for n in notes:
        c.drawString(36, y, n)
        y -= 14
    c.save()
    return buf.getvalue()


def records(today: date) -> list[dict]:
    # Products and invoices differ from the two sample documents, so a sample can be added alongside these.
    laptop_end = dates.add_months(today.replace(day=1), 1).replace(day=15)  # mid next month
    return [
        {"product": "Vireo Air 13 Laptop", "merchant": "Halden Computers", "price": 65000, "bought": dates.add_months(laptop_end, -12),
         "invoice": "HC-30962", "months": 12, "note": "12 months manufacturer warranty from date of purchase."},
        {"product": "Tessel Studio Headphones", "merchant": "Corvid Sound", "price": 2499, "bought": today - timedelta(days=7),
         "invoice": "CS-4410", "return_days": 10, "note": "Return within 10 days of purchase in original packaging."},
        {"product": "Meridian S2 Smartwatch", "merchant": "Meridian Time Co.", "price": 8999, "bought": dates.add_months(today, -4),
         "invoice": "MT-55102", "months": 24, "note": "24 months manufacturer warranty from date of purchase."},
    ]


async def seed(u: User) -> dict:
    if await u.db.one("purchases", {"user_id": f"eq.{u.id}", "is_demo": "is.true", "select": "id"}):
        raise ApiError(409, "conflict", "Demo records are already in your vault.")
    made = []
    try:
        for r in records(u.today):
            p = await purchase_service.create(u, PurchaseIn(
                product_name=r["product"], category="Electronics", merchant=r["merchant"], purchase_price=r["price"], purchase_date=r["bought"],
                invoice_number=r["invoice"],
                warranty=WarrantyIn(provider="Manufacturer", start_date=r["bought"], duration_months=r["months"], coverage_details=r["note"])
                if "months" in r else None,
                return_policy=ReturnPolicyIn(return_deadline=r["bought"] + timedelta(days=r["return_days"]), policy_text=r["note"],
                                             policy_source=f"{r['invoice']}.pdf") if "return_days" in r else None), demo=True)
            made.append(p["id"])
            pdf = invoice_pdf([("Invoice No", r["invoice"]), ("Invoice Date", f"{r['bought']:%d %b %Y}"), ("Customer", "Demo Customer")],
                              r["merchant"], r["product"], r["price"], [r["note"]])
            path = f"{u.id}/{uuid4()}.pdf"
            await storage_service.upload(u.db, path, pdf, "application/pdf")
            await u.db.insert("documents", {"user_id": u.id, "purchase_id": p["id"], "file_name": f"{r['invoice']}.pdf", "file_path": path,
                                            "mime_type": "application/pdf", "size_bytes": len(pdf), "document_type": "invoice",
                                            "processing_status": "confirmed"})
        for name, amount, cycle, days in (("Streamly Premium", 499, "monthly", 6), ("CloudNest Storage", 1300, "yearly", 48)):
            day = (u.today + timedelta(days=days)).isoformat()
            s = await u.db.insert("subscriptions", {"user_id": u.id, "service_name": name, "amount": amount, "currency": "INR",
                                                    "billing_cycle": cycle, "is_demo": True, "next_renewal": day, "billing_anchor": day})
            await reminder_service.sync_subscription(u.db, s, u.timezone)
    except Exception:
        await clear(u)
        raise
    return {"purchases": made}


async def clear(u: User) -> None:
    for r in await u.db.select("purchases", {"user_id": f"eq.{u.id}", "is_demo": "is.true", "select": "id"}):
        await purchase_service.delete(u, r["id"])
    await u.db.delete("subscriptions", {"user_id": f"eq.{u.id}", "is_demo": "is.true"})
