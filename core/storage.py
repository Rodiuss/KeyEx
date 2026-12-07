"""Локальное хранение прогресса и настроек в sqlite3 (ТЗ, неделя 7).

Агрегаты WPM/точности считаются из символов и времени, а не усреднением
готовых значений: общий WPM = все верные символы / 5 / все минуты.
Так короткая сессия не может перекосить статистику дня.

Если БД недоступна, объект переходит в деградированный режим: чтение
возвращает значения по умолчанию, запись игнорируется, ошибка в `error`.
"""

from __future__ import annotations

import json
import os
import sqlite3
import sys
import threading
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable, Mapping

SCHEMA = """
CREATE TABLE IF NOT EXISTS settings (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sessions (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL,
    language   TEXT NOT NULL,
    mode       TEXT NOT NULL,
    duration   REAL NOT NULL,
    wpm        REAL NOT NULL,
    cpm        REAL NOT NULL,
    accuracy   REAL NOT NULL,
    correct    INTEGER NOT NULL,
    errors     INTEGER NOT NULL,
    backspaces INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS key_stats (
    language TEXT NOT NULL,
    key      TEXT NOT NULL,
    weight   REAL NOT NULL,
    hits     INTEGER NOT NULL,
    misses   INTEGER NOT NULL,
    unlocked INTEGER NOT NULL DEFAULT 1,
    PRIMARY KEY (language, key)
);

CREATE INDEX IF NOT EXISTS idx_sessions_created ON sessions(created_at);
"""

# Общий WPM за период: (все верные символы / 5) / (все секунды / 60)
_SQL_WPM = (
    "COALESCE((SUM(correct) / 5.0) / (NULLIF(SUM(duration), 0) / 60.0), 0)"
)
# Общая точность за период: все верные / все нажатия
_SQL_ACC = (
    "COALESCE(SUM(correct) * 100.0 / NULLIF(SUM(correct + errors), 0), 0)"
)


def default_db_path() -> Path:
    """Каталог данных под каждую ОС; переопределяется переменной PYKEYBR_HOME."""
    override = os.environ.get("PYKEYBR_HOME")
    if override:
        base = Path(override)
    elif sys.platform == "win32":
        base = Path(os.environ.get("APPDATA", str(Path.home()))) / "PyKeybr"
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support" / "PyKeybr"
    else:
        base = Path(os.environ.get("XDG_DATA_HOME", str(Path.home() / ".local" / "share"))) / "pykeybr"
    return base / "progress.db"


class Storage:
    """Тонкая обёртка над sqlite3 с безопасной деградацией."""

    def __init__(self, path: str | Path | None = None) -> None:
        self.path = Path(path) if path is not None else default_db_path()
        self.error: str | None = None
        self._conn: sqlite3.Connection
        self._lock = threading.RLock()
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            conn = sqlite3.connect(str(self.path), check_same_thread=False)
            conn.row_factory = sqlite3.Row
            with conn:
                conn.executescript(SCHEMA)
            self._conn = conn
        except (OSError, sqlite3.Error) as exc:
            self.error = str(exc)

    @property
    def enabled(self) -> bool:
        return self._conn is not None

    def close(self) -> None:
        with self._lock:
            if self._conn is not None:
                try:
                    self._conn.close()
                except sqlite3.Error:
                    pass

    def __enter__(self) -> "Storage":
        return self

    def __exit__(self, *exc_info) -> None:
        self.close()

    # --- Настройки ---

    def load_settings(self) -> dict[str, Any]:
        if not self.enabled:
            return {}
        with self._lock:
            try:
                rows = self._conn.execute("SELECT key, value FROM settings").fetchall()
            except sqlite3.Error:
                return {}
        result: dict[str, Any] = {}
        for row in rows:
            try:
                result[row["key"]] = json.loads(row["value"])
            except (ValueError, TypeError):
                continue
        return result

    def save_settings(self, settings: Mapping[str, Any]) -> None:
        if not self.enabled:
            return
        payload = [(key, json.dumps(value)) for key, value in settings.items()]
        with self._lock:
            try:
                with self._conn:
                    self._conn.executemany(
                        "INSERT OR REPLACE INTO settings(key, value) VALUES(?, ?)",
                        payload,
                    )
            except sqlite3.Error:
                pass

    # --- Сессии ---

    def save_session(
        self,
        *,
        language: str,
        mode: str,
        duration: float,
        wpm: float,
        cpm: float,
        accuracy: float,
        correct: int,
        errors: int,
        backspaces: int,
    ) -> int | None:
        if not self.enabled:
            return None
        # локальное время — группировка «по дням» должна совпадать с днями пользователя
        created = datetime.now().isoformat(timespec="seconds")
        with self._lock:
            try:
                with self._conn:
                    cursor = self._conn.execute(
                        "INSERT INTO sessions(created_at, language, mode, duration, wpm,"
                        " cpm, accuracy, correct, errors, backspaces)"
                        " VALUES(?,?,?,?,?,?,?,?,?,?)",
                        (
                            created, language, mode, float(duration), float(wpm),
                            float(cpm), float(accuracy), int(correct), int(errors),
                            int(backspaces),
                        ),
                    )
                return cursor.lastrowid
            except sqlite3.Error:
                return None

    def recent_sessions(self, limit: int = 10) -> list[dict]:
        if not self.enabled:
            return []
        with self._lock:
            try:
                rows = self._conn.execute(
                    "SELECT * FROM sessions ORDER BY id DESC LIMIT ?", (int(limit),)
                ).fetchall()
            except sqlite3.Error:
                return []
        return [dict(row) for row in rows]

    def session_series(self, limit: int = 14) -> list[dict]:
        """Последние сессии от старых к новым — ряд для графика «по сессиям»."""
        if not self.enabled:
            return []
        with self._lock:
            try:
                rows = self._conn.execute(
                    "SELECT id, created_at, wpm, accuracy, duration, correct, errors"
                    " FROM sessions ORDER BY id DESC LIMIT ?",
                    (int(limit),),
                ).fetchall()
            except sqlite3.Error:
                return []
        return [dict(row) for row in reversed(rows)]

    def daily_stats(self, days: int = 14) -> list[dict]:
        """Агрегаты по дням, от старых к новым; WPM/точность взвешены по объёму."""
        if not self.enabled:
            return []
        with self._lock:
            try:
                rows = self._conn.execute(
                    "SELECT date(created_at) AS day, COUNT(*) AS sessions,"
                    " SUM(correct) AS correct, SUM(errors) AS errors,"
                    " SUM(duration) AS duration, MAX(wpm) AS best_wpm,"
                    f" {_SQL_WPM} AS wpm, {_SQL_ACC} AS accuracy"
                    " FROM sessions GROUP BY day ORDER BY day DESC LIMIT ?",
                    (int(days),),
                ).fetchall()
            except sqlite3.Error:
                return []
        return [dict(row) for row in reversed(rows)]

    def totals(self) -> dict:
        empty = {
            "sessions": 0, "best_wpm": 0.0, "avg_wpm": 0.0,
            "avg_accuracy": 0.0, "total_time": 0.0,
        }
        if not self.enabled:
            return empty
        with self._lock:
            try:
                row = self._conn.execute(
                    "SELECT COUNT(*) AS sessions, COALESCE(MAX(wpm), 0) AS best_wpm,"
                    " COALESCE(SUM(duration), 0) AS total_time,"
                    f" {_SQL_WPM} AS avg_wpm, {_SQL_ACC} AS avg_accuracy"
                    " FROM sessions"
                ).fetchone()
            except sqlite3.Error:
                return empty
        return dict(row) if row is not None else empty

    # --- Прогресс по клавишам ---

    def save_key_progress(self, language: str, rows: Iterable[Mapping]) -> None:
        if not self.enabled:
            return
        payload = [
            (
                language, str(row["key"]), float(row["weight"]),
                int(row["hits"]), int(row["misses"]), int(row.get("unlocked", 1)),
            )
            for row in rows
        ]
        if not payload:
            return
        with self._lock:
            try:
                with self._conn:
                    self._conn.executemany(
                        "INSERT OR REPLACE INTO key_stats"
                        "(language, key, weight, hits, misses, unlocked)"
                        " VALUES(?,?,?,?,?,?)",
                        payload,
                    )
            except sqlite3.Error:
                pass

    def load_key_progress(self, language: str) -> list[dict]:
        if not self.enabled:
            return []
        with self._lock:
            try:
                rows = self._conn.execute(
                    "SELECT key, weight, hits, misses, unlocked FROM key_stats"
                    " WHERE language = ? AND unlocked = 1",
                    (language,),
                ).fetchall()
            except sqlite3.Error:
                return []
        return [dict(row) for row in rows]

    def reset_progress(self) -> None:
        """Стереть сессии и прогресс клавиш; настройки сохраняются."""
        if not self.enabled:
            return
        with self._lock:
            try:
                with self._conn:
                    self._conn.execute("DELETE FROM sessions")
                    self._conn.execute("DELETE FROM key_stats")
            except sqlite3.Error:
                pass
