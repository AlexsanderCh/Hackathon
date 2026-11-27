"""SQLite: подключение, миграции, общие утилиты.

Используется встроенный модуль sqlite3 (без ORM), лёгкий механизм миграций
через таблицу schema_version. Секреты здесь НЕ хранятся.
"""
from __future__ import annotations

import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path

from . import config

# Каталог данных переопределяется переменной окружения AGENTHUB_DATA_DIR (или
# DATA_DIR); на Railway указывает на подключённый том /data. Значения хранятся
# как атрибуты модуля, чтобы тесты могли подменять их (db.DATA_DIR / db.DB_PATH).
DATA_DIR = config.data_dir()
DB_PATH = DATA_DIR / "agenthub.db"


def attachments_dir() -> Path:
    """Папка хранения файлов вложений (следует за DATA_DIR при переопределении)."""
    return DATA_DIR / "attachments"


def artifacts_dir() -> Path:
    """Папка хранения сформированных файлов (следует за DATA_DIR при переопределении)."""
    return DATA_DIR / "artifacts"

# Каждый элемент — список SQL-инструкций одной миграции.
MIGRATIONS: list[list[str]] = [
    # --- Миграция 1: начальная схема (этап 2) ---
    [
        """
        CREATE TABLE IF NOT EXISTS agents (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            purpose TEXT NOT NULL DEFAULT '',
            system_instructions TEXT NOT NULL DEFAULT '',
            provider TEXT NOT NULL DEFAULT '',
            model TEXT NOT NULL DEFAULT '',
            allowed_tools TEXT NOT NULL DEFAULT '[]',
            max_steps INTEGER NOT NULL DEFAULT 10,
            time_limit_s INTEGER NOT NULL DEFAULT 300,
            token_limit INTEGER NOT NULL DEFAULT 0,
            is_template INTEGER NOT NULL DEFAULT 0,
            status TEXT NOT NULL DEFAULT 'active',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS conversations (
            id TEXT PRIMARY KEY,
            agent_id TEXT NOT NULL REFERENCES agents(id) ON DELETE CASCADE,
            title TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS messages (
            id TEXT PRIMARY KEY,
            conversation_id TEXT NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
            role TEXT NOT NULL,
            content TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS task_runs (
            id TEXT PRIMARY KEY,
            conversation_id TEXT REFERENCES conversations(id) ON DELETE SET NULL,
            agent_id TEXT,
            provider TEXT NOT NULL DEFAULT '',
            model TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL DEFAULT 'created',
            created_at TEXT NOT NULL,
            finished_at TEXT
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS agent_steps (
            id TEXT PRIMARY KEY,
            task_run_id TEXT REFERENCES task_runs(id) ON DELETE CASCADE,
            label TEXT NOT NULL DEFAULT '',
            detail TEXT NOT NULL DEFAULT '',
            state TEXT NOT NULL DEFAULT 'done',
            created_at TEXT NOT NULL
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS attachments (
            id TEXT PRIMARY KEY,
            task_run_id TEXT,
            conversation_id TEXT,
            original_name TEXT NOT NULL DEFAULT '',
            stored_name TEXT NOT NULL DEFAULT '',
            size_bytes INTEGER NOT NULL DEFAULT 0,
            mime_type TEXT NOT NULL DEFAULT '',
            kind TEXT NOT NULL DEFAULT 'in',
            created_at TEXT NOT NULL
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS artifacts (
            id TEXT PRIMARY KEY,
            task_run_id TEXT,
            name TEXT NOT NULL DEFAULT '',
            path TEXT NOT NULL DEFAULT '',
            size_bytes INTEGER NOT NULL DEFAULT 0,
            kind TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS usage_records (
            id TEXT PRIMARY KEY,
            task_run_id TEXT,
            provider TEXT NOT NULL DEFAULT '',
            model TEXT NOT NULL DEFAULT '',
            input_tokens INTEGER NOT NULL DEFAULT 0,
            output_tokens INTEGER NOT NULL DEFAULT 0,
            cached_tokens INTEGER NOT NULL DEFAULT 0,
            cost TEXT NOT NULL DEFAULT '',
            currency TEXT NOT NULL DEFAULT '',
            rate_rub REAL,
            rate_date TEXT NOT NULL DEFAULT '',
            rate_source TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS app_settings (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        )
        """,
    ],
    # --- Миграция 2: снапшот расчёта стоимости (этап 3A.1) ---
    [
        "ALTER TABLE usage_records ADD COLUMN cost_rub REAL",
        "ALTER TABLE usage_records ADD COLUMN calc_meta TEXT NOT NULL DEFAULT ''",
    ],
    # --- Миграция 3: привязка вложения к сообщению (этап 3A.2) ---
    [
        "ALTER TABLE attachments ADD COLUMN message_id TEXT",
    ],
    # --- Миграция 4: привязка артефакта к чату/сообщению/агенту (этап 3A.3) ---
    [
        "ALTER TABLE artifacts ADD COLUMN conversation_id TEXT",
        "ALTER TABLE artifacts ADD COLUMN message_id TEXT",
        "ALTER TABLE artifacts ADD COLUMN agent_id TEXT",
    ],
]


def get_conn() -> sqlite3.Connection:
    """Открыть новое соединение (каждый запрос — своё, потокобезопасно)."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def migrate() -> None:
    """Применить все неприменённые миграции."""
    conn = get_conn()
    try:
        conn.execute(
            "CREATE TABLE IF NOT EXISTS schema_version (version INTEGER PRIMARY KEY)"
        )
        row = conn.execute("SELECT COALESCE(MAX(version), 0) AS v FROM schema_version").fetchone()
        current = int(row["v"])
        for idx, statements in enumerate(MIGRATIONS, start=1):
            if idx <= current:
                continue
            for stmt in statements:
                conn.execute(stmt)
            conn.execute("INSERT INTO schema_version (version) VALUES (?)", (idx,))
        conn.commit()
    finally:
        conn.close()


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def new_id() -> str:
    return str(uuid.uuid4())
