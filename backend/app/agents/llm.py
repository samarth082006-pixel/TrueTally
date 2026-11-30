"""OpenAI-compatible chat client. Model and URL come from the environment."""
import json
import logging
import re
import time
from contextvars import ContextVar
from typing import TypeVar
from urllib.parse import urlsplit

import httpx
from pydantic import BaseModel, ValidationError

from app.config import get_settings

log = logging.getLogger("truetally")
T = TypeVar("T", bound=BaseModel)
_down_until = 0.0
GATEWAY_HOST = "ai-gateway.vercel.sh"
# The deployment's own identity for this request. Set only when running on Vercel.
vercel_oidc: ContextVar[str] = ContextVar("vercel_oidc", default="")


class LLMUnavailable(Exception):
    pass


def ready() -> bool:
    return get_settings().llm_configured and time.monotonic() >= _down_until


def parse_json(text: str):
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.S).strip()
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end <= start:
        raise ValueError("no JSON object")
    return json.loads(text[start:end + 1])


def credential(url: str) -> str:
    """A configured key wins. The Vercel identity token goes to Vercel's gateway and nowhere else."""
    if key := get_settings().llm_api_key:
        return key
    parts = urlsplit(url)
    return vercel_oidc.get() if parts.scheme == "https" and parts.hostname == GATEWAY_HOST else ""


def _reason(r: httpx.Response) -> str:
    """Status plus the host's machine-readable error type. Never its message, which could echo document text."""
    try:
        kind = str(r.json()["error"]["type"])
    except (ValueError, KeyError, TypeError):
        kind = ""
    return f"{r.status_code} {kind}".strip() if re.fullmatch(r"[a-z_]{1,60}", kind) else str(r.status_code)


async def _chat(messages: list[dict], model: str, max_tokens: int) -> str:
    global _down_until
    s = get_settings()
    url = s.llm_api_url.rstrip("/")
    if not url.endswith("/chat/completions"):
        url += "/chat/completions"
    payload: dict = {"model": model, "messages": messages, "temperature": 0, "max_tokens": max_tokens,
                     "response_format": {"type": "json_object"}}
    if s.llm_disable_thinking:
        payload["chat_template_kwargs"] = {"enable_thinking": False}
    payload |= s.llm_extra_body
    key = credential(url)
    headers = {"Authorization": f"Bearer {key}"} if key else {}
    try:
        async with httpx.AsyncClient(timeout=s.llm_timeout_seconds) as c:
            r = await c.post(url, json=payload, headers=headers)
            if r.status_code == 400:  # some hosts reject json_object; the prompt and validators still apply
                log.info("llm retry without response_format: %s", _reason(r))
                payload.pop("response_format")
                r = await c.post(url, json=payload, headers=headers)
        r.raise_for_status()
        return r.json()["choices"][0]["message"]["content"] or ""
    except (httpx.HTTPError, KeyError, IndexError, ValueError, TypeError) as e:
        _down_until = time.monotonic() + 20  # don't make every step wait on a dead endpoint
        status = _reason(e.response) if isinstance(e, httpx.HTTPStatusError) else ""
        log.warning("llm call failed: %s %s", type(e).__name__, status)
        raise LLMUnavailable(f"{type(e).__name__} {status}".strip())


async def complete(system: str, user: str, schema: type[T], image_url: str | None = None, max_tokens: int = 1800) -> T:
    """One validated object, with a single repair attempt. Raises LLMUnavailable otherwise."""
    if not ready():
        raise LLMUnavailable("not_configured" if not get_settings().llm_configured else "cooling_down")
    s = get_settings()
    content: str | list = user
    model = s.llm_model
    if image_url and s.llm_vision_model:
        model = s.llm_vision_model
        content = [{"type": "text", "text": user}, {"type": "image_url", "image_url": {"url": image_url}}]
    messages: list[dict] = [{"role": "system", "content": system}, {"role": "user", "content": content}]
    for attempt in range(2):
        raw = await _chat(messages, model, max_tokens)
        try:
            return schema.model_validate(parse_json(raw))
        except (ValueError, ValidationError) as e:
            if attempt:
                break
            problem = "; ".join(f"{'.'.join(map(str, x['loc']))}: {x['msg']}" for x in e.errors()[:5]) \
                if isinstance(e, ValidationError) else "not a JSON object"
            fields = ",".join(".".join(map(str, x["loc"])) for x in e.errors()[:5]) if isinstance(e, ValidationError) else "json"
            log.warning("llm reply needed a repair: %s %s", schema.__name__, fields)  # field names only, never values
            messages += [{"role": "assistant", "content": raw[:4000]},
                         {"role": "user", "content": f"That was invalid ({problem}). Reply with only the corrected JSON object."}]
    raise LLMUnavailable("invalid_output")
