from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    supabase_url: str
    # Used only for DELETE /account. User requests run with the caller's own token.
    supabase_service_role_key: str = ""
    # Public key sent as the gateway `apikey`; falls back to the service key.
    supabase_anon_key: str = ""
    # Needed for projects on the legacy shared secret. Asymmetric keys use JWKS.
    supabase_jwt_secret: str = ""
    supabase_bucket: str = "documents"

    llm_api_url: str = ""
    llm_api_key: str = ""
    llm_model: str = ""
    llm_vision_model: str = ""
    llm_timeout_seconds: float = 60
    # Qwen3 servers (vLLM, llama.cpp) accept this; leave off for hosts that reject it.
    llm_disable_thinking: bool = False
    # JSON merged into each request, for host-specific options such as provider pinning.
    llm_extra_body: dict = {}

    ocr_engine: str = "auto"  # auto | paddle | rapid
    max_upload_mb: int = 10
    # Vercel sets VERCEL=1. Work left after a response may be frozen there, so analysis runs inside the request.
    vercel: str = ""
    max_pdf_pages: int = 10

    frontend_url: str = "http://localhost:3000"
    environment: str = "development"

    @property
    def llm_configured(self) -> bool:
        return bool(self.llm_api_url and self.llm_model)

    @property
    def api_key(self) -> str:
        return self.supabase_anon_key or self.supabase_service_role_key

    @property
    def cors_origins(self) -> list[str]:
        return [o.strip().rstrip("/") for o in self.frontend_url.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
