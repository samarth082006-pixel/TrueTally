"""End-to-end flows against real Supabase Auth, PostgREST and Postgres RLS."""
import io
import time
from datetime import date, timedelta

import httpx
import pytest

from tests.conftest import SAMPLES, Person, key


def add(p, **over):
    r = p.call("POST", "/purchases", json={"product_name": "Desk Lamp", "category": "Home & Furniture", "merchant": "Brightside", "purchase_price": "1499.50",
                                           "purchase_date": str(date.today() - timedelta(days=3)), **over})
    assert r.status_code == 201, r.text
    return r.json()


def upload(p, name, mime, data=None):
    return p.call("POST", "/documents/upload", files={"file": (name, data if data is not None else (SAMPLES / name).read_bytes(), mime)})


def analyze(p, doc_id):
    assert p.call("POST", f"/documents/{doc_id}/analyze").status_code == 202
    for _ in range(240):
        s = p.call("GET", f"/documents/{doc_id}/status").json()
        if s["status"] in ("ready", "failed"):
            return s
        time.sleep(0.5)
    raise AssertionError("analysis did not finish")


# Flow 1 ---------------------------------------------------------------------
def test_register_login_dashboard(client):
    p = Person(client, "new")
    r = httpx.post("http://127.0.0.1:54321/auth/v1/token?grant_type=password", json={"email": p.email, "password": p.password})
    assert r.status_code == 200
    p.headers = {"Authorization": f"Bearer {r.json()['access_token']}"}
    d = p.call("GET", "/dashboard/summary")
    assert d.status_code == 200 and d.json()["purchase_count"] == 0 and d.json()["money_at_risk"] == []
    bad = httpx.post("http://127.0.0.1:54321/auth/v1/token?grant_type=password", json={"email": p.email, "password": "wrong"})
    assert bad.status_code == 400


# Flow 2 + 3 -----------------------------------------------------------------
@pytest.mark.parametrize("name,mime,engine", [("aster-laptop-invoice.pdf", "application/pdf", ("PDF text layer",)),
                                              ("lumen-headphones-receipt.png", "image/png", ("PaddleOCR", "RapidOCR"))])
def test_receipt_to_purchase_to_reminder(alice, name, mime, engine):
    up = upload(alice, name, mime)
    assert up.status_code == 201 and "file_path" not in up.json()
    doc_id = up.json()["id"]
    assert analyze(alice, doc_id)["status"] == "ready"
    doc = alice.call("GET", f"/documents/{doc_id}").json()
    d, f = doc["draft"], doc["draft"]["fields"]
    assert doc["ocr_engine"] in engine
    assert alice.call("GET", "/purchases").json()["total"] == 0, "nothing is saved before confirmation"
    laptop = "aster" in name
    assert f["total_amount"]["value"] == (65000 if laptop else 2499)
    assert f["product_name"]["value"] == ("Aster Book 14 Laptop" if laptop else "Lumen Wireless Headphones")
    assert f["merchant"]["value"] == ("Northgate Electronics" if laptop else "Soundhaus Audio")
    assert f["purchase_date"]["value"] and f["total_amount"]["evidence"] and d["policy"]["warranty_months"]["value"] == 12
    c = d["computed"]
    if laptop:
        assert d["policy"]["replacement_window_days"]["value"] == 7 and c["exact"]["replacement_deadline"] is False
        assert any("optional" in a for a in d["ambiguities"])
    else:
        assert d["policy"]["return_window_days"]["value"] == 10

    body = {"product_name": f["product_name"]["value"] + " (edited)", "category": "Electronics", "merchant": f["merchant"]["value"],
            "purchase_price": f["total_amount"]["value"], "purchase_date": f["purchase_date"]["value"], "invoice_number": f["invoice_number"]["value"],
            "warranty": {"duration_months": 12, "end_date": c["warranty_end"]},
            "return_policy": {"return_deadline": c["return_deadline"], "replacement_deadline": c["replacement_deadline"]}, "document_id": doc_id}
    saved = alice.call("POST", "/purchases", json=body)
    assert saved.status_code == 201, saved.text
    p = saved.json()
    assert p["product_name"].endswith("(edited)") and p["documents"][0]["id"] == doc_id
    assert p["warranty"]["verification_status"] == "source_verified"
    assert p["return_policy"]["verification_status"] == ("user_confirmed" if laptop else "source_verified")
    again = alice.call("POST", "/purchases", json=body)
    assert again.status_code == 409, "a document can't be confirmed twice"
    assert alice.call("GET", "/purchases").json()["total"] == 1

    radar = alice.call("GET", "/reminders").json()["items"]
    due = {r["reminder_type"]: r["due_date"] for r in radar}
    assert due["warranty_expiry"] == c["warranty_end"]
    assert due.get("return_deadline") == c["return_deadline"] and due.get("replacement_deadline") == c["replacement_deadline"]
    r0 = radar[0]
    done = alice.call("PATCH", f"/reminders/{r0['id']}", json={"status": "completed"})
    assert done.json()["status"] == "completed"
    assert r0["id"] not in [r["id"] for r in alice.call("GET", "/reminders?status=pending").json()["items"]]
    alice.call("PATCH", f"/reminders/{r0['id']}", json={"status": "dismissed"})
    runs = alice.rest("GET", "agent_runs?select=agent_name,status,input_summary").json()
    assert {r["agent_name"] for r in runs} >= {"purchase_intelligence", "policy_intelligence", "action_planning"}
    assert not any("Headphones" in (r["input_summary"] or "") for r in runs)
    url = alice.call("GET", f"/documents/{doc_id}/url").json()["url"]
    assert httpx.get(url).content == (SAMPLES / name).read_bytes()


def test_reminder_sync_is_idempotent_and_follows_edits(alice):
    soon, later = str(date.today() + timedelta(days=5)), str(date.today() + timedelta(days=9))
    p = add(alice, return_policy={"return_deadline": soon}, warranty={"duration_months": 12})
    assert p["warranty"]["start_date"] == p["purchase_date"] and p["warranty"]["verification_status"] == "user_confirmed"
    assert len(p["reminders"]) == 2
    ret = next(r for r in p["reminders"] if r["reminder_type"] == "return_deadline")
    assert ret["priority"] == "critical"
    alice.call("PATCH", f"/reminders/{ret['id']}", json={"status": "completed"})
    same = alice.call("PATCH", f"/purchases/{p['id']}", json={"notes": "x"}).json()
    assert len(same["reminders"]) == 2 and next(r for r in same["reminders"] if r["id"] == ret["id"])["status"] == "completed"
    moved = alice.call("PATCH", f"/purchases/{p['id']}", json={"return_policy": {"return_deadline": later}}).json()
    again = next(r for r in moved["reminders"] if r["reminder_type"] == "return_deadline")
    assert again["due_date"] == later and again["status"] == "pending"
    assert alice.call("PATCH", f"/purchases/{p['id']}", json={"return_policy": None}).json()["return_policy"] is None
    assert alice.call("PATCH", f"/purchases/{p['id']}", json={"status": "returned"}).json()["reminders"] == []
    back = alice.call("PATCH", f"/purchases/{p['id']}", json={"status": "active"}).json()
    assert [r["reminder_type"] for r in back["reminders"]] == ["warranty_expiry"]
    assert {"created", "returned", "restored"} <= {e["event_type"] for e in back["events"]}


def test_window_days_are_computed_by_the_backend(alice):
    bought = date.today() - timedelta(days=2)
    p = add(alice, purchase_date=str(bought), return_policy={"return_window_days": 10})
    assert p["return_policy"]["return_deadline"] == str(bought + timedelta(days=10))
    p = add(alice, purchase_date=None, return_policy={"return_window_days": 10})
    assert p["return_policy"] is None and p["reminders"] == []


def test_system_reminder_dates_cannot_be_edited_directly(alice):
    p = add(alice, warranty={"duration_months": 12})
    r = alice.call("PATCH", f"/reminders/{p['reminders'][0]['id']}", json={"due_date": "2030-01-01"})
    assert r.status_code == 422 and r.json()["error"]["code"] == "derived_reminder"


def test_maintenance_and_custom_reminders(alice):
    p = add(alice, purchase_date=str(date.today() - timedelta(days=40)), maintenance_interval_months=1)
    assert p["reminders"][0]["reminder_type"] == "maintenance" and p["reminders"][0]["days_left"] >= 0
    r = alice.call("POST", "/reminders", json={"title": "Clean filter", "due_date": str(date.today()), "purchase_id": p["id"], "reminder_type": "maintenance"})
    assert r.status_code == 201 and r.json()["source"] == "user" and not r.json()["overdue"]


def test_timezone_change_keeps_the_calendar_day(alice):
    p = add(alice, warranty={"end_date": "2027-06-01"})
    assert p["reminders"][0]["due_at"].startswith("2027-06-01T18:29:59")
    assert alice.call("PATCH", "/profile", json={"timezone": "America/New_York"}).json()["timezone"] == "America/New_York"
    r = alice.call("GET", f"/purchases/{p['id']}").json()["reminders"][0]
    assert r["due_date"] == "2027-06-01" and r["due_at"].startswith("2027-06-02T03:59:59")
    assert alice.call("PATCH", "/profile", json={"timezone": "Mars/Base"}).status_code == 422


# Flow 4 ---------------------------------------------------------------------
def ask(p, q):
    r = p.call("POST", "/ai/search", json={"question": q})
    assert r.status_code == 200, r.text
    return r.json()


def test_time_machine_on_demo_records(alice):
    assert alice.call("POST", "/demo").status_code == 201
    assert alice.call("POST", "/demo").status_code == 409
    names = lambda r: [x["product_name"] for x in r["purchases"]]  # noqa: E731
    r = ask(alice, "Which of my warranties expire next month?")
    assert names(r) == ["Vireo Air 13 Laptop"] and r["purchases"][0]["id"] and "Laptop" in r["answer"] and r["purchases"][0]["evidence"]
    assert names(ask(alice, "Find my laptop invoice.")) == ["Vireo Air 13 Laptop"]
    r = ask(alice, "How much did I spend on electronics?")
    assert "₹76,498" in r["answer"] and len(r["purchases"]) == 3
    assert names(ask(alice, "Which products are still within their return period?")) == ["Tessel Studio Headphones"]
    assert names(ask(alice, "Show purchases from Corvid Sound")) == ["Tessel Studio Headphones"]
    r = ask(alice, "Show purchases from Amazon.")
    assert r["purchases"] == [] and r["total_matches"] == 0 and "No purchases" in r["answer"]
    assert ask(alice, "Find my refrigerator invoice")["purchases"] == []
    assert len(ask(alice, "Which warranties are still active?")["purchases"]) == 2
    assert len(ask(alice, "What renews in the next 30 days?")["subscriptions"]) == 1
    assert names(ask(alice, "What was my most expensive purchase?")) == ["Vireo Air 13 Laptop"]
    assert ask(alice, "Is my Tessel headphones still under warranty?")["answer"].endswith("no warranty is recorded for it.")
    assert names(ask(alice, "purchases over 5000")) == ["Vireo Air 13 Laptop", "Meridian S2 Smartwatch"] or len(ask(alice, "purchases over 5000")["purchases"]) == 2

    d = alice.call("GET", "/dashboard/summary").json()
    assert d["purchase_value"] == [{"currency": "INR", "amount": 76498.0}] and d["active_warranties"] == 2 and d["has_demo"]
    at_risk = {x["product_name"] for x in d["at_risk"]}
    assert "Tessel Studio Headphones" in at_risk
    assert d["money_at_risk"][0]["amount"] == sum(x["purchase_price"] for x in d["recent_purchases"] if x["product_name"] in at_risk)
    doc = alice.call("GET", "/purchases").json()["items"][0]["documents"][0]
    assert httpx.get(alice.call("GET", f"/documents/{doc['id']}/url").json()["url"]).content.startswith(b"%PDF")
    real = add(alice)
    assert alice.call("DELETE", "/demo").status_code == 204
    assert [x["id"] for x in alice.call("GET", "/purchases").json()["items"]] == [real["id"]]
    assert alice.call("GET", "/subscriptions").json()["items"] == []


def test_search_input_is_never_executed(alice):
    add(alice)
    for q in ["'; drop table purchases; --", "from x),user_id.neq.0,(y", 'find my "*),or=(id.gt.0" lamp', "%%% ___ ***"]:
        assert alice.call("POST", "/ai/search", json={"question": q}).status_code == 200
        assert alice.call("GET", "/purchases", params={"q": q}).status_code == 200
    assert alice.call("GET", "/purchases").json()["total"] == 1


# Flow 5 ---------------------------------------------------------------------
def test_claim_draft(alice):
    p = add(alice, warranty={"duration_months": 12})
    r = alice.call("POST", "/ai/claim-draft", json={"purchase_id": p["id"], "issue": "The lamp flickers.", "kind": "warranty"})
    assert r.status_code == 200
    d = r.json()
    assert "Desk Lamp" in d["body"] and "The lamp flickers." in d["body"] and d["facts"]["status"] == "confirmed" and d["facts"]["needs_verification"]


# Flow 6 ---------------------------------------------------------------------
def test_privacy_through_the_api(alice, bob):
    p = add(alice, warranty={"duration_months": 12})
    doc = upload(alice, "aster-laptop-invoice.pdf", "application/pdf").json()
    sub = alice.call("POST", "/subscriptions", json={"service_name": "S", "amount": "1", "next_renewal": "2027-01-01"}).json()
    rem = p["reminders"][0]
    for method, path, body in [
        ("GET", f"/purchases/{p['id']}", None), ("PATCH", f"/purchases/{p['id']}", {"product_name": "stolen"}), ("DELETE", f"/purchases/{p['id']}", None),
        ("GET", f"/documents/{doc['id']}", None), ("GET", f"/documents/{doc['id']}/url", None), ("POST", f"/documents/{doc['id']}/analyze", None),
        ("GET", f"/documents/{doc['id']}/status", None), ("DELETE", f"/documents/{doc['id']}", None), ("PATCH", f"/reminders/{rem['id']}", {"status": "completed"}),
        ("PATCH", f"/subscriptions/{sub['id']}", {"amount": "9"}), ("DELETE", f"/subscriptions/{sub['id']}", None),
        ("POST", "/reminders", {"title": "x", "due_date": "2027-01-01", "purchase_id": p["id"]}),
        ("POST", "/ai/claim-draft", {"purchase_id": p["id"], "issue": "broken thing"}), ("POST", "/purchases", {"product_name": "x", "document_id": doc["id"]}),
    ]:
        r = bob.call(method, path, json=body) if body else bob.call(method, path)
        assert r.status_code == 404, f"{method} {path}: {r.status_code} {r.text}"
    assert bob.call("GET", "/purchases").json()["total"] == 0 and ask(bob, "show all my purchases")["purchases"] == []
    r = bob.call("POST", "/purchases", json={"product_name": "x", "user_id": alice.id})
    assert r.status_code == 422, "user_id in a body is refused"
    assert alice.call("GET", f"/purchases/{p['id']}").json()["product_name"] == "Desk Lamp"


def test_privacy_at_the_database(alice, bob):
    """The same checks with the backend out of the way: RLS alone has to hold."""
    p = add(alice, warranty={"duration_months": 12}, return_policy={"return_deadline": "2027-01-01"})
    doc = upload(alice, "aster-laptop-invoice.pdf", "application/pdf").json()
    for table in ("profiles", "purchases", "documents", "warranties", "return_policies", "reminders", "purchase_events", "agent_runs", "subscriptions"):
        rows = bob.rest("GET", table).json()
        assert all(r.get("user_id", bob.id) == bob.id for r in rows) and not any(r.get("purchase_id") == p["id"] for r in rows), table
        anon = httpx.get(f"http://127.0.0.1:54321/rest/v1/{table}", headers={"apikey": key("anon"), "Authorization": f"Bearer {key('anon')}"})
        assert anon.status_code in (401, 403, 404), f"{table} is readable anonymously"
    assert bob.rest("PATCH", f"purchases?id=eq.{p['id']}", json={"product_name": "stolen"}).json() == []
    assert bob.rest("DELETE", f"purchases?id=eq.{p['id']}").json() == []
    mine = add(bob)
    for table, row in [
        ("purchases", {"user_id": alice.id, "product_name": "planted"}), ("warranties", {"purchase_id": p["id"]}),
        ("reminders", {"user_id": bob.id, "purchase_id": p["id"], "title": "t", "reminder_type": "custom", "due_date": "2027-01-01", "due_at": "2027-01-01T00:00:00Z"}),
        ("reminders", {"user_id": alice.id, "title": "t", "reminder_type": "custom", "due_date": "2027-01-01", "due_at": "2027-01-01T00:00:00Z"}),
        ("purchase_events", {"purchase_id": p["id"], "event_type": "x"}), ("agent_runs", {"user_id": alice.id, "agent_name": "x", "status": "failed"}),
        ("documents", {"user_id": bob.id, "file_name": "x", "file_path": f"{alice.id}/x.pdf", "mime_type": "application/pdf"}),
        ("documents", {"user_id": bob.id, "purchase_id": p["id"], "file_name": "x", "file_path": f"{bob.id}/x.pdf", "mime_type": "application/pdf"}),
    ]:
        assert bob.rest("POST", table, json=row).status_code in (401, 403), f"insert into {table} {row}"
    assert bob.rest("PATCH", f"purchases?id=eq.{mine['id']}", json={"user_id": alice.id}).status_code == 403, "can't give rows away"
    args = {"p_fields": {"product_name": "x", "status": "active"}, "p_warranty": None, "p_return": None, "p_reminders": [], "p_event": None}
    r = bob.rest("POST", "rpc/save_purchase", json={**args, "p_purchase_id": p["id"]})
    assert r.status_code >= 400
    r = bob.rest("POST", "rpc/save_purchase", json={**args, "p_purchase_id": None, "p_document_id": doc["id"]})
    assert r.status_code >= 400
    assert alice.rest("DELETE", f"purchase_events?purchase_id=eq.{p['id']}").status_code == 403, "history is append-only"
    assert alice.call("GET", f"/purchases/{p['id']}").json()["product_name"] == "Desk Lamp"


def test_privacy_in_storage(alice, bob):
    doc = upload(alice, "aster-laptop-invoice.pdf", "application/pdf").json()
    path = f"documents/{alice.id}/{doc['id']}.pdf"
    assert alice.storage("GET", f"object/authenticated/{path}").status_code == 200
    assert bob.storage("GET", f"object/authenticated/{path}").status_code == 404
    assert bob.storage("POST", f"object/sign/{path}", json={"expiresIn": 60}).status_code == 404
    assert bob.storage("POST", f"object/documents/{alice.id}/planted.pdf", content=b"%PDF-", headers={"Content-Type": "application/pdf"}).status_code == 403
    assert bob.storage("DELETE", "object/documents", json={"prefixes": [f"{alice.id}/{doc['id']}.pdf"]}).json() == []
    assert alice.storage("GET", f"object/authenticated/{path}").status_code == 200


@pytest.mark.parametrize("headers", [{}, {"Authorization": "Bearer nope"}, {"Authorization": "Basic abc"}, {"Authorization": f"Bearer {key('anon')}"},
                                     {"Authorization": f"Bearer {key('service_role')}"}])
def test_unauthenticated_is_rejected(client, headers):
    for path in ("/purchases", "/dashboard/summary", "/reminders", "/subscriptions", "/profile", "/documents", "/ai/status"):
        r = client.get(f"/api/v1{path}", headers=headers)
        assert r.status_code == 401 and r.json()["error"]["code"] == "unauthorized"


# Failure handling -----------------------------------------------------------
def test_invalid_uploads(alice):
    for name, mime, data, status in [("a.exe", "application/pdf", b"MZ", 415), ("a.png", "image/png", b"", 422), ("a.svg", "image/svg+xml", b"<svg/>", 415),
                                     ("a.jpg", "image/jpeg", b"\xff\xd8\xff" + b"0" * (11 * 2**20), 413)]:
        r = upload(alice, name, mime, data)
        assert r.status_code == status and r.json()["error"]["message"], name
    r = alice.call("POST", "/documents/upload", files={"file": ("../../etc/passwd\r\n<x>.pdf", (SAMPLES / "aster-laptop-invoice.pdf").read_bytes(), "application/pdf")})
    assert r.status_code == 201 and "/" not in r.json()["file_name"] and "<" not in r.json()["file_name"]


def test_unreadable_image_fails_cleanly(alice):
    from PIL import Image
    buf = io.BytesIO()
    Image.new("RGB", (400, 400), "white").save(buf, "PNG")
    doc = upload(alice, "blank.png", "image/png", buf.getvalue()).json()
    s = analyze(alice, doc["id"])
    assert s["status"] == "failed" and "readable text" in s["error"]
    p = add(alice, document_id=doc["id"])
    assert p["documents"][0]["id"] == doc["id"], "a failed document can still be entered by hand"


def test_ocr_engine_crash_fails_cleanly(alice, monkeypatch):
    from app.services import ocr_service

    def boom(*_):
        raise RuntimeError("secret receipt text")
    monkeypatch.setattr(ocr_service, "RUNNERS", {"rapid": ("json", boom, "RapidOCR")})
    doc = upload(alice, "lumen-headphones-receipt.png", "image/png").json()
    s = analyze(alice, doc["id"])
    assert s["status"] == "failed" and "secret" not in s["error"]


def test_validation_errors_are_consistent(alice):
    for body in ({}, {"product_name": ""}, {"product_name": "x", "purchase_price": -1}, {"product_name": "x", "purchase_price": "NaN"},
                 {"product_name": "x", "currency": "rupees"}, {"product_name": "x", "category": "Nope"}, {"product_name": "x", "purchase_date": "soon"},
                 {"product_name": "x", "warranty": {"start_date": "2026-02-01", "end_date": "2026-01-01"}}):
        r = alice.call("POST", "/purchases", json=body)
        assert r.status_code == 422 and r.json()["error"]["code"] == "validation_error", body
    r = alice.call("POST", "/purchases", json={"product_name": "x", "purchase_date": "2026-02-01", "return_policy": {"return_deadline": "2026-01-01"}})
    assert r.status_code == 422
    assert alice.call("GET", "/purchases/not-a-uuid").status_code == 422
    assert alice.call("GET", "/nowhere").json()["error"]["code"] == "http_error"


def test_list_filters_sort_and_pages(alice):
    for i, (n, price) in enumerate([("Alpha", "10"), ("Beta", "30"), ("Gamma", "20")]):
        add(alice, product_name=n, purchase_price=price, merchant=f"M{i}", purchase_date=f"2026-01-0{i + 1}")
    names = lambda q: [x["product_name"] for x in alice.call("GET", f"/purchases?{q}").json()["items"]]  # noqa: E731
    assert names("sort=price_desc") == ["Beta", "Gamma", "Alpha"] and names("sort=date_asc") == ["Alpha", "Beta", "Gamma"]
    assert names("q=bet") == ["Beta"] and names("merchant=M2") == ["Gamma"] and names("category=Electronics") == []
    assert names("page_size=2&page=2&sort=date_desc") == ["Alpha"] and names("page=99") == []
    assert alice.call("GET", "/purchases/facets").json()["merchants"] == ["M0", "M1", "M2"]


def test_subscriptions_roll_and_total(alice):
    past = date.today() - timedelta(days=40)
    s = alice.call("POST", "/subscriptions", json={"service_name": "Streamly", "amount": "499", "next_renewal": str(past)}).json()
    alice.call("POST", "/subscriptions", json={"service_name": "Cloud", "amount": "1200", "billing_cycle": "yearly", "next_renewal": "2027-05-01"})
    alice.call("POST", "/subscriptions", json={"service_name": "News", "amount": "10", "currency": "USD", "next_renewal": str(past), "auto_renewal": False})
    data = alice.call("GET", "/subscriptions").json()
    by = {x["service_name"]: x for x in data["items"]}
    assert by["Streamly"]["days_left"] >= 0 and by["News"]["days_left"] == -40
    assert data["recurring"] == [{"currency": "INR", "monthly": 599.0, "yearly": 7188.0}, {"currency": "USD", "monthly": 10.0, "yearly": 120.0}]
    rem = [r for r in alice.call("GET", "/reminders").json()["items"] if r["subscription_id"] == s["id"]]
    assert len(rem) == 1 and rem[0]["due_date"] == by["Streamly"]["next_renewal"]
    alice.call("PATCH", f"/subscriptions/{s['id']}", json={"status": "cancelled"})
    assert not [r for r in alice.call("GET", "/reminders").json()["items"] if r["subscription_id"] == s["id"]]
    assert alice.call("DELETE", f"/subscriptions/{s['id']}").status_code == 204


def test_rate_limit(alice):
    codes = [alice.call("POST", "/ai/claim-draft", json={"purchase_id": "00000000-0000-0000-0000-000000000000", "issue": "broken"}).status_code for _ in range(12)]
    assert codes[:10] == [404] * 10 and codes[10:] == [429] * 2


def test_delete_purchase_removes_the_file(alice):
    doc = upload(alice, "aster-laptop-invoice.pdf", "application/pdf").json()
    p = add(alice, document_id=doc["id"])
    assert alice.call("DELETE", f"/purchases/{p['id']}").status_code == 204
    assert alice.storage("GET", f"object/authenticated/documents/{alice.id}/{doc['id']}.pdf").status_code == 404


def test_delete_account(client):
    p, other = Person(client, "leaver"), Person(client, "stayer")
    kept = upload(other, "aster-laptop-invoice.pdf", "application/pdf").json()
    add(other, document_id=kept["id"])
    doc = upload(p, "aster-laptop-invoice.pdf", "application/pdf").json()
    add(p, document_id=doc["id"])
    assert p.call("DELETE", "/account", json={"confirm": "DELETE"}).status_code == 422
    assert p.call("DELETE", "/account", json={"confirm": other.email}).status_code == 422
    assert p.call("GET", f"/documents/{doc['id']}/status").status_code == 200, "a refused deletion touches nothing"
    assert p.call("DELETE", "/account", json={"confirm": p.email}).status_code == 204
    r = httpx.post("http://127.0.0.1:54321/auth/v1/token?grant_type=password", json={"email": p.email, "password": p.password})
    assert r.status_code == 400
    assert len(other.call("GET", "/purchases").json()["items"]) == 1
    url = other.call("GET", f"/documents/{kept['id']}/url").json()["url"]
    assert httpx.get(url).content.startswith(b"%PDF"), "another account keeps its records and files"


def test_cors_and_health(client):
    assert client.get("/api/v1/health").json()["status"] == "ok"
    ok = client.options("/api/v1/purchases", headers={"Origin": "http://localhost:3000", "Access-Control-Request-Method": "GET"})
    bad = client.options("/api/v1/purchases", headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "GET"})
    assert ok.headers["access-control-allow-origin"] == "http://localhost:3000" and "access-control-allow-origin" not in bad.headers


def test_inline_analysis_finishes_before_responding(alice, monkeypatch):
    """The mode used on Vercel."""
    from app.config import get_settings
    monkeypatch.setattr(get_settings(), "vercel", "1")
    doc = upload(alice, "aster-laptop-invoice.pdf", "application/pdf").json()
    r = alice.call("POST", f"/documents/{doc['id']}/analyze")
    assert r.status_code == 202 and r.json()["processing_status"] == "ready" and r.json()["draft"]["fields"]["total_amount"]["value"] == 65000
