"""Durable key-value storage for workflow runs and workspaces.

SQLite is the default and survives restarts on a single machine. Deployments with
several instances (e.g. Vercel) need the shared Redis REST store: set
KV_REST_API_URL and KV_REST_API_TOKEN.
"""

import asyncio
import logging
import os
import sqlite3
import tempfile
import time
from pathlib import Path
from typing import Any, List, Optional, Protocol

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)

BACKEND_DIR = Path(__file__).resolve().parents[2]


def is_serverless() -> bool:
    """True on Vercel, where work outliving the response is not guaranteed to finish."""
    return bool(os.getenv("VERCEL"))


class Store(Protocol):
    async def get(self, key: str) -> Optional[str]: ...

    async def set(self, key: str, value: str, ttl_seconds: int) -> None: ...


class SQLiteStore:
    def __init__(self, path: Path):
        self._path = Path(path)

    def _run(self, work):
        self._path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(self._path, timeout=10)
        try:
            with connection:  # commits, or rolls back on error
                connection.execute(
                    "CREATE TABLE IF NOT EXISTS records (key TEXT PRIMARY KEY, value TEXT NOT NULL, expires_at REAL NOT NULL)"
                )
                return work(connection)
        finally:
            connection.close()

    async def get(self, key: str) -> Optional[str]:
        def work(connection):
            return connection.execute(
                "SELECT value FROM records WHERE key = ? AND expires_at > ?", (key, time.time())
            ).fetchone()

        row = await asyncio.to_thread(self._run, work)
        return row[0] if row else None

    async def set(self, key: str, value: str, ttl_seconds: int) -> None:
        def work(connection):
            now = time.time()
            connection.execute("DELETE FROM records WHERE expires_at <= ?", (now,))
            connection.execute("INSERT OR REPLACE INTO records VALUES (?, ?, ?)", (key, value, now + ttl_seconds))

        await asyncio.to_thread(self._run, work)


class RedisRestStore:
    """Redis over HTTPS using the Upstash / Vercel KV REST protocol."""

    def __init__(self, url: str, token: str, transport: Optional[httpx.AsyncBaseTransport] = None):
        self._url = url
        self._headers = {"Authorization": f"Bearer {token}"}
        self._transport = transport

    async def _command(self, *command: Any) -> Any:
        parts: List[Any] = list(command)
        async with httpx.AsyncClient(timeout=10.0, transport=self._transport) as client:
            response = await client.post(self._url, headers=self._headers, json=parts)
            response.raise_for_status()
            return response.json().get("result")

    async def get(self, key: str) -> Optional[str]:
        return await self._command("GET", key)

    async def set(self, key: str, value: str, ttl_seconds: int) -> None:
        await self._command("SET", key, value, "EX", ttl_seconds)


_store: Optional[Store] = None


def get_store() -> Store:
    global _store
    if _store is None:
        if settings.KV_REST_API_URL and settings.KV_REST_API_TOKEN:
            _store = RedisRestStore(settings.KV_REST_API_URL, settings.KV_REST_API_TOKEN)
        else:
            if is_serverless():
                logger.warning("KV_REST_API_URL is not set: workflow runs are only visible to one server instance.")
            default_dir = Path(tempfile.gettempdir()) / "invenio" if is_serverless() else BACKEND_DIR / ".data"
            _store = SQLiteStore((Path(settings.DATA_DIR) if settings.DATA_DIR else default_dir) / "invenio.db")
    return _store
