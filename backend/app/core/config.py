"""
Configuration — app/core/config.py

Reads settings from the environment, or from a .env file in the project folder.
All provider API settings live here.

Environment variables → see .env.example in project root.
"""

import json
from pathlib import Path
from typing import Annotated, Any, Literal

from pydantic import field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

_BACKEND_DIR = Path(__file__).resolve().parents[2]
# The later file wins, so backend/.env can override the project's
ENV_FILES = (_BACKEND_DIR.parent / ".env", _BACKEND_DIR / ".env")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ENV_FILES,
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ── Application ───────────────────────────────
    APP_NAME: str = "Invenio"
    ENVIRONMENT: Literal["development", "staging", "production"] = "development"
    LOG_LEVEL: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    API_V1_PREFIX: str = "/api/v1"

    # ── CORS ──────────────────────────────────────
    # In the environment: addresses separated by commas, or a JSON list
    CORS_ORIGINS: Annotated[list[str], NoDecode] = ["http://localhost:3000", "http://localhost:5173"]

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def _split_origins(cls, value: Any) -> Any:
        if not isinstance(value, str):
            return value
        if value.lstrip().startswith("["):
            return json.loads(value)
        return [origin.strip() for origin in value.split(",") if origin.strip()]

    # ── Research Provider Config ──────────────────
    # OpenAlex: polite pool requires an email for higher rate limits
    OPENALEX_EMAIL: str = "research@invenio.ai"
    OPENALEX_BASE_URL: str = "https://api.openalex.org"
    # Optional free key: without one, OpenAlex gives each IP address a small daily budget
    OPENALEX_API_KEY: str = ""

    # arXiv: no auth required; be polite with delays
    ARXIV_BASE_URL: str = "https://export.arxiv.org/api"

    # Crossref: mailto improves rate limit tier
    CROSSREF_BASE_URL: str = "https://api.crossref.org"
    CROSSREF_MAILTO: str = "research@invenio.ai"

    # ── HTTP Client ───────────────────────────────
    # Timeout per provider request
    HTTP_TIMEOUT_SECONDS: float = 15.0
    # Max results per provider per query 
    PROVIDER_MAX_RESULTS: int = 25

    # ── Storage ───────────────────────────────────
    # Folder for the SQLite file; empty = backend/.data
    DATA_DIR: str = ""
    # Shared Redis over REST (Upstash / Vercel KV); required on Vercel
    KV_REST_API_URL: str = ""
    KV_REST_API_TOKEN: str = ""

    # ── Abuse protection ──────────────────────────
    # The API has no login: when True, any visitor can spend the server's LLM keys
    ALLOW_SERVER_LLM_KEYS: bool = False
    GEMINI_API_KEY: str = ""
    OPENAI_API_KEY: str = ""
    # Any OpenAI-compatible server. Set here only, never by a visitor: a visitor who could
    # choose the address could make this server call machines on its own network
    OPENAI_BASE_URL: str = "https://api.openai.com/v1"
    OPENAI_MODEL: str = "gpt-6-luna"
    # How long a reasoning model may think; leave empty for models that do not reason
    OPENAI_REASONING_EFFORT: str = "low"
    GEMINI_MODEL: str = "gemini-3.5-flash-lite"
    # Requests per minute per visitor; 0 disables the limit
    RATE_LIMIT_DISCOVERY_PER_MINUTE: int = 10
    RATE_LIMIT_SEARCH_PER_MINUTE: int = 60


# Singleton — import from here everywhere
settings = Settings()
