"""Local SQLite storage for the desktop resume editor.

No network access is used. The default database is placed in the operating
system's per-user application data directory; tests can inject a temporary path.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import sqlite3
import sys
from typing import Any

from .models import clone_resume, new_resume, now_iso

APP_DIRECTORY = "MagicResume"


def default_data_directory() -> Path:
    """Return a private, conventional per-user data directory."""
    if sys.platform == "win32":
        configured_root = os.environ.get("LOCALAPPDATA")
        root = Path(configured_root).expanduser() if configured_root else Path.home() / "AppData" / "Local"
        return root / APP_DIRECTORY
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / APP_DIRECTORY
    configured_root = os.environ.get("XDG_DATA_HOME")
    root = Path(configured_root).expanduser() if configured_root else Path.home() / ".local" / "share"
    return root / "magic-resume"


class ResumeRepository:
    """A small SQLite repository that stores each resume as JSON locally."""

    def __init__(self, database_path: str | Path | None = None) -> None:
        if database_path is None:
            data_directory = default_data_directory()
            data_directory.mkdir(parents=True, exist_ok=True)
            self.database_path = data_directory / "resumes.sqlite3"
        else:
            self.database_path = Path(database_path).expanduser().resolve()
            self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(str(self.database_path), timeout=10)
        connection.row_factory = sqlite3.Row
        return connection

    def _initialize(self) -> None:
        with self._connect() as connection:
            connection.execute("PRAGMA journal_mode = WAL")
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS resumes (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    payload TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_resumes_updated_at "
                "ON resumes(updated_at DESC)"
            )
            connection.execute(
                "CREATE TABLE IF NOT EXISTS app_settings ("
                "key TEXT PRIMARY KEY, value TEXT NOT NULL)"
            )

    def get_setting(self, key: str, default: Any = None) -> Any:
        """Read one small app-level setting from the local SQLite database."""
        with self._connect() as connection:
            row = connection.execute(
                "SELECT value FROM app_settings WHERE key = ?", (key,)
            ).fetchone()
        if row is None:
            return default
        try:
            return json.loads(row["value"])
        except (TypeError, json.JSONDecodeError):
            return default

    def set_setting(self, key: str, value: Any) -> None:
        """Persist one app-level setting locally as JSON."""
        payload = json.dumps(value, ensure_ascii=False)
        with self._connect() as connection:
            connection.execute(
                "INSERT INTO app_settings (key, value) VALUES (?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (str(key), payload),
            )

    def list_resumes(self) -> list[dict[str, str]]:
        """Return resume metadata ordered by most recently saved."""
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT id, title, created_at, updated_at FROM resumes "
                "ORDER BY updated_at DESC, title COLLATE NOCASE"
            ).fetchall()
        return [dict(row) for row in rows]

    def get(self, resume_id: str) -> dict[str, Any] | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT payload FROM resumes WHERE id = ?", (resume_id,)
            ).fetchone()
        if row is None:
            return None
        value = json.loads(row["payload"])
        if not isinstance(value, dict):
            return None
        return value

    def save(self, resume: dict[str, Any]) -> dict[str, Any]:
        """Insert or update a resume and return the saved payload."""
        if not isinstance(resume, dict) or not resume.get("id"):
            raise ValueError("简历必须包含有效的本地 ID。")

        saved = dict(resume)
        saved.setdefault("created_at", now_iso())
        saved["updated_at"] = now_iso()
        resume_id = str(saved["id"])
        title = str(saved.get("title") or "我的简历").strip() or "我的简历"
        saved["title"] = title
        payload = json.dumps(saved, ensure_ascii=False, indent=2)

        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO resumes (id, title, payload, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    title = excluded.title,
                    payload = excluded.payload,
                    updated_at = excluded.updated_at
                """,
                (
                    resume_id,
                    title,
                    payload,
                    str(saved["created_at"]),
                    str(saved["updated_at"]),
                ),
            )
        return saved

    def create(self, title: str = "我的简历") -> dict[str, Any]:
        return self.save(new_resume(title))

    def duplicate(self, resume_id: str) -> dict[str, Any]:
        source = self.get(resume_id)
        if source is None:
            raise KeyError(f"找不到简历：{resume_id}")
        return self.save(clone_resume(source))

    def delete(self, resume_id: str) -> bool:
        with self._connect() as connection:
            cursor = connection.execute("DELETE FROM resumes WHERE id = ?", (resume_id,))
        return cursor.rowcount > 0

    def count(self) -> int:
        with self._connect() as connection:
            row = connection.execute("SELECT COUNT(*) AS count FROM resumes").fetchone()
        return int(row["count"] if row else 0)
