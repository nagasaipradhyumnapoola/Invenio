"""The setup steps say: copy .env.example to .env in the project folder. That has to work."""

from pathlib import Path

from app.core.config import ENV_FILES, Settings

PROJECT = Path(__file__).resolve().parents[2]


def test_the_backend_starts_with_the_example_settings_file():
    settings = Settings(_env_file=PROJECT / ".env.example")
    assert settings.CORS_ORIGINS == ["http://localhost:3000"]
    assert settings.ALLOW_SERVER_LLM_KEYS is False


def test_several_origins_can_be_separated_by_commas_or_written_as_json(monkeypatch):
    monkeypatch.setenv("CORS_ORIGINS", "https://a.example, https://b.example")
    assert Settings(_env_file=None).CORS_ORIGINS == ["https://a.example", "https://b.example"]
    monkeypatch.setenv("CORS_ORIGINS", '["https://a.example"]')
    assert Settings(_env_file=None).CORS_ORIGINS == ["https://a.example"]


def test_the_settings_file_is_found_from_any_start_folder():
    assert PROJECT / ".env" in ENV_FILES
    assert all(Path(f).is_absolute() for f in ENV_FILES)


def test_health_says_what_is_running():
    from fastapi.testclient import TestClient

    from app.main import app

    body = TestClient(app).get("/health").json()
    assert body == {"status": "healthy", "version": "0.1.0"}


def test_a_server_key_in_the_settings_file_is_used(monkeypatch):
    from app.core.config import settings
    from app.cross_domain.llm_access import resolve_llm

    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setattr(settings, "ALLOW_SERVER_LLM_KEYS", True)
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "from-the-file", raising=False)
    assert "from-the-file" in resolve_llm(None, None)
