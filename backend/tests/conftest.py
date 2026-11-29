import os
import time
from pathlib import Path

import jwt

SECRET = os.environ.get("LOCAL_JWT_SECRET", "local-dev-jwt-secret-at-least-32-characters-long")


def key(role):
    return jwt.encode({"role": role, "iss": "supabase-local", "exp": 4102444800}, SECRET, "HS256")


# Set before the app is imported. Real environment values never leak into tests.
os.environ.update({
    "SUPABASE_URL": "http://127.0.0.1:54321", "SUPABASE_ANON_KEY": key("anon"), "SUPABASE_SERVICE_ROLE_KEY": key("service_role"),
    "SUPABASE_JWT_SECRET": SECRET, "SUPABASE_BUCKET": "documents", "LLM_API_URL": "", "LLM_API_KEY": "", "LLM_MODEL": "",
    "LLM_VISION_MODEL": "", "FRONTEND_URL": "http://localhost:3000", "ENVIRONMENT": "test",
})

import httpx  # noqa: E402
import pytest  # noqa: E402

from app.agents import llm  # noqa: E402
from app.config import get_settings  # noqa: E402
from app.utils import rate_limit  # noqa: E402

SAMPLES = Path(__file__).resolve().parents[2] / "frontend" / "public" / "samples"


@pytest.fixture(autouse=True)
def clean(monkeypatch):
    rate_limit._hits.clear()
    monkeypatch.setattr(llm, "_down_until", 0.0)
    yield


@pytest.fixture
def model(monkeypatch):
    """Script the model: pass replies in call order. Everything above the HTTP call is real."""
    def install(*replies):
        s = get_settings()
        monkeypatch.setattr(s, "llm_api_url", "http://model.test/v1")
        monkeypatch.setattr(s, "llm_model", "scripted")
        queue = list(replies)
        calls = []

        async def chat(messages, name, max_tokens):
            calls.append(messages)
            return queue.pop(0) if len(queue) > 1 else queue[0]
        monkeypatch.setattr(llm, "_chat", chat)
        return calls
    return install


def stack_up():
    try:
        return httpx.get("http://127.0.0.1:54321/auth/v1/health", timeout=2).status_code == 200
    except httpx.HTTPError:
        return False


@pytest.fixture(scope="session")
def client():
    if not stack_up():
        pytest.skip("local Supabase stack isn't running (see dev/local-supabase/README.md)")
    from fastapi.testclient import TestClient

    from app.main import app
    with TestClient(app, raise_server_exceptions=False) as c:
        yield c


class Person:
    def __init__(self, client, name):
        self.email = f"{name}-{time.time_ns()}@example.com"
        self.password = "correct horse battery"
        r = httpx.post("http://127.0.0.1:54321/auth/v1/signup", json={"email": self.email, "password": self.password}, timeout=20)
        r.raise_for_status()
        self.token, self.id = r.json()["access_token"], r.json()["user"]["id"]
        self.client = client
        self.headers = {"Authorization": f"Bearer {self.token}"}

    def call(self, method, path, **kw):
        return self.client.request(method, f"/api/v1{path}", headers=self.headers, **kw)

    def rest(self, method, path, **kw):
        """Straight to the Supabase Data API, bypassing our backend."""
        return httpx.request(method, f"http://127.0.0.1:54321/rest/v1/{path}", timeout=20,
                             headers={**self.headers, "apikey": key("anon"), "Prefer": "return=representation"}, **kw)

    def storage(self, method, path, **kw):
        return httpx.request(method, f"http://127.0.0.1:54321/storage/v1/{path}", timeout=20,
                             headers={**self.headers, **kw.pop("headers", {})}, **kw)


@pytest.fixture
def alice(client):
    return Person(client, "alice")


@pytest.fixture
def bob(client):
    return Person(client, "bob")
