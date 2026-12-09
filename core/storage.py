"""Локальное хранение настроек, прогресса и истории сессий в sqlite3 (ТЗ, неделя 7).

Модуль не зависит от UI. Файл БД по умолчанию создаётся в корне проекта
(переносимый режим — базу видно рядом с main.py). Путь переопределяется
переменной окружения PYKEYBR_DB или аргументом конструктора Storage(path).
"""

from __future__ import annotations

import sys
import json
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Mapping

DB_FILENAME = "pykeybr.sqlite3"
APP_DIR_NAME = "KeyEx"

# корень проекта: .../project/core/storage.py -> .../project
PROJECT_ROOT = Path(__file__).resolve().parent.parent

_SCHEMA = """
CREATE TABLE IF NOT EXISTS settings (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS key_stats (
    language TEXT NOT NULL,
    key      TEXT NOT NULL,
    weight   REAL NOT NULL,
    attempts INTEGER NOT NULL DEFAULT 0,
    hits     INTEGER NOT NULL DEFAULT 0,
    misses   INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (language, key)
);

CREATE TABLE IF NOT EXISTS sessions (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    language    TEXT NOT NULL,
    mode        TEXT NOT NULL,
    finished_at TEXT NOT NULL,
    duration    REAL NOT NULL,
    correct     INTEGER NOT NULL,
    net_correct INTEGER NOT NULL,
    errors      INTEGER NOT NULL,
    backspaces  INTEGER NOT NULL,
    wpm         REAL NOT NULL,
    cpm         REAL NOT NULL,
    accuracy    REAL NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_sessions_lang ON sessions(language, id);
"""


def _user_data_dir() -> Path:
    """Каталог пользовательских данных по правилам ОС."""
    if sys.platform == "win32":
        base = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    else:
        base = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share"))
    return base / APP_DIR_NAME


def default_db_path() -> Path:
    """Приоритет: PYKEYBR_DB → каталог пользователя (сборка) → корень проекта (dev)."""
    override = os.environ.get("PYKEYBR_DB")
    if override:
        return Path(override).expanduser()
    if getattr(sys, "frozen", False):        # PyInstaller / Nuitka
        return _user_data_dir() / DB_FILENAME
    return PROJECT_ROOT / DB_FILENAME


class Storage:
    """Тонкая обёртка над sqlite3: настройки, прогресс клавиш, история сессий."""

    def __init__(self, path: str | Path | None = None) -> None:
        self.path = Path(path).expanduser() if path is not None else default_db_path()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(self.path))
        self._conn.row_factory = sqlite3.Row
        self._conn.executescript(_SCHEMA)
        self._conn.commit()

    def close(self) -> None:
        self._conn.close()

    # --- Настройки ---

    def load_settings(self, defaults: Mapping[str, Any]) -> dict[str, Any]:
        """Значения из БД поверх defaults; неизвестные/битые ключи игнорируются."""
        result = dict(defaults)
        rows = self._conn.execute("SELECT key, value FROM settings").fetchall()
        for row in rows:
            if row["key"] not in result:
                continue
            try:
                result[row["key"]] = json.loads(row["value"])
            except (json.JSONDecodeError, TypeError):
                continue
        return result

    def save_setting(self, key: str, value: Any) -> None:
        self._conn.execute(
            "INSERT INTO settings(key, value) VALUES(?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (key, json.dumps(value, ensure_ascii=False)),
        )
        self._conn.commit()

    # --- Прогресс клавиш ---

    def load_key_rows(self, language: str) -> list[dict]:
        rows = self._conn.execute(
            "SELECT key, weight, attempts, hits, misses FROM key_stats WHERE language = ?",
            (language,),
        ).fetchall()
        return [dict(row) for row in rows]

    def save_key_rows(self, language: str, rows: Iterable[Mapping]) -> None:
        rows = list(rows)
        with self._conn:
            self._conn.execute("DELETE FROM key_stats WHERE language = ?", (language,))
            self._conn.executemany(
                "INSERT INTO key_stats(language, key, weight, attempts, hits, misses) "
                "VALUES(?, ?, ?, ?, ?, ?)",
                [
                    (language, r["key"], float(r["weight"]), int(r["attempts"]),
                     int(r["hits"]), int(r["misses"]))
                    for r in rows
                ],
            )

    # --- История сессий ---

    def add_session(
        self,
        *,
        language: str,
        mode: str,
        duration: float,
        correct: int,
        net_correct: int,
        errors: int,
        backspaces: int,
        wpm: float,
        cpm: float,
        accuracy: float,
    ) -> None:
        finished_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
        with self._conn:
            self._conn.execute(
                "INSERT INTO sessions(language, mode, finished_at, duration, correct, "
                "net_correct, errors, backspaces, wpm, cpm, accuracy) "
                "VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (language, mode, finished_at, duration, correct, net_correct,
                 errors, backspaces, wpm, cpm, accuracy),
            )

    def recent_sessions(self, language: str, limit: int = 10) -> list[dict]:
        rows = self._conn.execute(
            "SELECT * FROM sessions WHERE language = ? ORDER BY id DESC LIMIT ?",
            (language, limit),
        ).fetchall()
        return [dict(row) for row in rows]

    def session_count(self, language: str) -> int:
        row = self._conn.execute(
            "SELECT COUNT(*) AS n FROM sessions WHERE language = ?", (language,)
        ).fetchone()
        return int(row["n"])

    def best_wpm(self, language: str) -> float:
        row = self._conn.execute(
            "SELECT MAX(wpm) AS m FROM sessions WHERE language = ?", (language,)
        ).fetchone()
        return float(row["m"]) if row["m"] is not None else 0.0
