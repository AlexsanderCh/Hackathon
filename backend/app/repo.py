"""Доступ к данным (репозиторий). Работает поверх sqlite3, возвращает dict."""
from __future__ import annotations

import json

from . import db

# Внутренние технические защиты (НЕ отображаются в форме агента):
# ограничение шагов агентного цикла, таймаут запроса, лимит токенов/расхода.
DEFAULT_MAX_STEPS = 20
DEFAULT_TIME_LIMIT_S = 600
DEFAULT_TOKEN_LIMIT = 0


def _row_to_dict(row) -> dict:
    return {k: row[k] for k in row.keys()}


def _agent_to_dict(row) -> dict:
    """Преобразовать строку БД агента в dict для API: allowed_tools —
    JSON-строка → list[str], is_template — INTEGER → bool."""
    d = _row_to_dict(row)
    tools = d.get("allowed_tools")
    if isinstance(tools, str):
        try:
            d["allowed_tools"] = json.loads(tools)
        except (ValueError, TypeError):
            d["allowed_tools"] = []
    elif tools is None:
        d["allowed_tools"] = []
    d["is_template"] = bool(d.get("is_template"))
    return d


# ---------- Агенты ----------


def list_agents(include_archived: bool = True) -> list[dict]:
    conn = db.get_conn()
    try:
        if include_archived:
            rows = conn.execute("SELECT * FROM agents ORDER BY created_at ASC").fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM agents WHERE status != 'archived' ORDER BY created_at ASC"
            ).fetchall()
        return [_agent_to_dict(r) for r in rows]
    finally:
        conn.close()


def get_agent(agent_id: str) -> dict | None:
    conn = db.get_conn()
    try:
        row = conn.execute("SELECT * FROM agents WHERE id = ?", (agent_id,)).fetchone()
        return _agent_to_dict(row) if row else None
    finally:
        conn.close()


def create_agent(data: dict) -> dict:
    conn = db.get_conn()
    try:
        agent_id = db.new_id()
        now = db.now_iso()
        conn.execute(
            """
            INSERT INTO agents (id, name, purpose, system_instructions, provider, model,
                allowed_tools, max_steps, time_limit_s, token_limit, is_template, status,
                created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                agent_id,
                data["name"],
                data.get("purpose", ""),
                data.get("system_instructions", ""),
                data.get("provider", ""),
                data.get("model", ""),
                json.dumps([], ensure_ascii=False),  # инструменты — этап 4 (авто-определение)
                DEFAULT_MAX_STEPS,
                DEFAULT_TIME_LIMIT_S,
                DEFAULT_TOKEN_LIMIT,
                0,
                "active",
                now,
                now,
            ),
        )
        conn.commit()
        return get_agent(agent_id)
    finally:
        conn.close()


def update_agent(agent_id: str, data: dict) -> dict | None:
    existing = get_agent(agent_id)
    if existing is None:
        return None
    merged = {**existing, **{k: v for k, v in data.items() if v is not None}}
    conn = db.get_conn()
    try:
        conn.execute(
            """
            UPDATE agents SET name=?, purpose=?, system_instructions=?, provider=?, model=?,
                allowed_tools=?, max_steps=?, time_limit_s=?, token_limit=?, status=?,
                updated_at=?
            WHERE id=?
            """,
            (
                merged["name"],
                merged["purpose"],
                merged["system_instructions"],
                merged["provider"],
                merged["model"],
                json.dumps(merged["allowed_tools"], ensure_ascii=False),
                merged["max_steps"],
                merged["time_limit_s"],
                merged["token_limit"],
                merged["status"],
                db.now_iso(),
                agent_id,
            ),
        )
        conn.commit()
        return get_agent(agent_id)
    finally:
        conn.close()


def delete_agent(agent_id: str) -> bool:
    conn = db.get_conn()
    try:
        cur = conn.execute("DELETE FROM agents WHERE id = ?", (agent_id,))
        conn.commit()
        return cur.rowcount > 0
    finally:
        conn.close()


# ---------- Беседы ----------


def list_conversations(agent_id: str | None = None) -> list[dict]:
    conn = db.get_conn()
    try:
        if agent_id:
            rows = conn.execute(
                "SELECT * FROM conversations WHERE agent_id = ? ORDER BY created_at ASC",
                (agent_id,),
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM conversations ORDER BY created_at ASC").fetchall()
        return [_row_to_dict(r) for r in rows]
    finally:
        conn.close()


def get_conversation(conversation_id: str) -> dict | None:
    conn = db.get_conn()
    try:
        row = conn.execute(
            "SELECT * FROM conversations WHERE id = ?", (conversation_id,)
        ).fetchone()
        return _row_to_dict(row) if row else None
    finally:
        conn.close()


def create_conversation(agent_id: str, title: str = "") -> dict:
    conn = db.get_conn()
    try:
        conv_id = db.new_id()
        now = db.now_iso()
        conn.execute(
            "INSERT INTO conversations (id, agent_id, title, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
            (conv_id, agent_id, title, now, now),
        )
        conn.commit()
        return get_conversation(conv_id)
    finally:
        conn.close()


def list_messages(conversation_id: str) -> list[dict]:
    conn = db.get_conn()
    try:
        rows = conn.execute(
            "SELECT * FROM messages WHERE conversation_id = ? ORDER BY created_at ASC",
            (conversation_id,),
        ).fetchall()
        return [_row_to_dict(r) for r in rows]
    finally:
        conn.close()


def add_message(conversation_id: str, role: str, content: str, status: str = "") -> dict:
    conn = db.get_conn()
    try:
        msg_id = db.new_id()
        now = db.now_iso()
        conn.execute(
            "INSERT INTO messages (id, conversation_id, role, content, status, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (msg_id, conversation_id, role, content, status, now),
        )
        conn.execute(
            "UPDATE conversations SET updated_at = ? WHERE id = ?", (now, conversation_id)
        )
        conn.commit()
        return {
            "id": msg_id,
            "conversation_id": conversation_id,
            "role": role,
            "content": content,
            "status": status,
            "created_at": now,
        }
    finally:
        conn.close()


def get_message(message_id: str) -> dict | None:
    conn = db.get_conn()
    try:
        row = conn.execute("SELECT * FROM messages WHERE id = ?", (message_id,)).fetchone()
        return _row_to_dict(row) if row else None
    finally:
        conn.close()


# ---------- Вложения ----------


def create_attachment(
    conversation_id: str,
    original_name: str,
    stored_name: str,
    size_bytes: int,
    mime_type: str,
    message_id: str | None = None,
) -> dict:
    conn = db.get_conn()
    try:
        att_id = db.new_id()
        now = db.now_iso()
        conn.execute(
            "INSERT INTO attachments (id, task_run_id, conversation_id, message_id, original_name, "
            "stored_name, size_bytes, mime_type, kind, created_at) "
            "VALUES (?, NULL, ?, ?, ?, ?, ?, ?, 'in', ?)",
            (att_id, conversation_id, message_id, original_name, stored_name, size_bytes, mime_type, now),
        )
        conn.commit()
        return {
            "id": att_id,
            "conversation_id": conversation_id,
            "message_id": message_id,
            "original_name": original_name,
            "stored_name": stored_name,
            "size_bytes": size_bytes,
            "mime_type": mime_type,
            "kind": "in",
            "created_at": now,
        }
    finally:
        conn.close()


def list_attachments(conversation_id: str) -> list[dict]:
    conn = db.get_conn()
    try:
        rows = conn.execute(
            "SELECT * FROM attachments WHERE conversation_id = ? ORDER BY created_at ASC",
            (conversation_id,),
        ).fetchall()
        return [_row_to_dict(r) for r in rows]
    finally:
        conn.close()


def get_attachment(attachment_id: str) -> dict | None:
    conn = db.get_conn()
    try:
        row = conn.execute("SELECT * FROM attachments WHERE id = ?", (attachment_id,)).fetchone()
        return _row_to_dict(row) if row else None
    finally:
        conn.close()


def delete_attachment(attachment_id: str) -> dict | None:
    conn = db.get_conn()
    try:
        row = conn.execute("SELECT * FROM attachments WHERE id = ?", (attachment_id,)).fetchone()
        if row is None:
            return None
        conn.execute("DELETE FROM attachments WHERE id = ?", (attachment_id,))
        conn.commit()
        return _row_to_dict(row)
    finally:
        conn.close()


def link_attachments_to_message(message_id: str, attachment_ids: list[str]) -> int:
    """Привязать вложения к сообщению. Возвращает число обновлённых."""
    conn = db.get_conn()
    try:
        count = 0
        for att_id in attachment_ids:
            cur = conn.execute(
                "UPDATE attachments SET message_id = ? WHERE id = ?", (message_id, att_id)
            )
            count += cur.rowcount
        conn.commit()
        return count
    finally:
        conn.close()


def list_attachments_for_message(message_id: str) -> list[dict]:
    conn = db.get_conn()
    try:
        rows = conn.execute(
            "SELECT * FROM attachments WHERE message_id = ? ORDER BY created_at ASC",
            (message_id,),
        ).fetchall()
        return [_row_to_dict(r) for r in rows]
    finally:
        conn.close()


# ---------- Артефакты (сформированные файлы) ----------


def create_artifact(
    conversation_id: str | None,
    message_id: str | None,
    agent_id: str | None,
    task_run_id: str | None,
    name: str,
    stored_name: str,
    size_bytes: int,
    kind: str,
) -> dict:
    conn = db.get_conn()
    try:
        art_id = db.new_id()
        now = db.now_iso()
        conn.execute(
            "INSERT INTO artifacts (id, task_run_id, conversation_id, message_id, agent_id, name, "
            "path, size_bytes, kind, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (art_id, task_run_id, conversation_id, message_id, agent_id, name, stored_name, size_bytes, kind, now),
        )
        conn.commit()
        return {
            "id": art_id,
            "task_run_id": task_run_id,
            "conversation_id": conversation_id,
            "message_id": message_id,
            "agent_id": agent_id,
            "name": name,
            "path": stored_name,
            "size_bytes": size_bytes,
            "kind": kind,
            "created_at": now,
        }
    finally:
        conn.close()


def list_artifacts(conversation_id: str) -> list[dict]:
    conn = db.get_conn()
    try:
        rows = conn.execute(
            "SELECT * FROM artifacts WHERE conversation_id = ? ORDER BY created_at ASC",
            (conversation_id,),
        ).fetchall()
        return [_row_to_dict(r) for r in rows]
    finally:
        conn.close()


def list_artifacts_for_message(message_id: str) -> list[dict]:
    conn = db.get_conn()
    try:
        rows = conn.execute(
            "SELECT * FROM artifacts WHERE message_id = ? ORDER BY created_at ASC",
            (message_id,),
        ).fetchall()
        return [_row_to_dict(r) for r in rows]
    finally:
        conn.close()


def get_artifact(artifact_id: str) -> dict | None:
    conn = db.get_conn()
    try:
        row = conn.execute("SELECT * FROM artifacts WHERE id = ?", (artifact_id,)).fetchone()
        return _row_to_dict(row) if row else None
    finally:
        conn.close()


def delete_artifact(artifact_id: str) -> dict | None:
    conn = db.get_conn()
    try:
        row = conn.execute("SELECT * FROM artifacts WHERE id = ?", (artifact_id,)).fetchone()
        if row is None:
            return None
        conn.execute("DELETE FROM artifacts WHERE id = ?", (artifact_id,))
        conn.commit()
        return _row_to_dict(row)
    finally:
        conn.close()


def link_artifacts_to_message(message_id: str, artifact_ids: list[str]) -> int:
    conn = db.get_conn()
    try:
        count = 0
        for aid in artifact_ids:
            cur = conn.execute(
                "UPDATE artifacts SET message_id = ? WHERE id = ?", (message_id, aid)
            )
            count += cur.rowcount
        conn.commit()
        return count
    finally:
        conn.close()


# ---------- Запуски и usage ----------


def create_task_run(
    conversation_id: str, agent_id: str, provider: str, model: str
) -> dict:
    """Создать запись запуска (одно обращение к API)."""
    conn = db.get_conn()
    try:
        run_id = db.new_id()
        now = db.now_iso()
        conn.execute(
            "INSERT INTO task_runs (id, conversation_id, agent_id, provider, model, status, created_at) "
            "VALUES (?, ?, ?, ?, ?, 'running', ?)",
            (run_id, conversation_id, agent_id, provider, model, now),
        )
        conn.commit()
        return {
            "id": run_id,
            "conversation_id": conversation_id,
            "agent_id": agent_id,
            "provider": provider,
            "model": model,
            "status": "running",
            "created_at": now,
        }
    finally:
        conn.close()


def finish_task_run(run_id: str, status: str) -> None:
    conn = db.get_conn()
    try:
        conn.execute(
            "UPDATE task_runs SET status = ?, finished_at = ? WHERE id = ?",
            (status, db.now_iso(), run_id),
        )
        conn.commit()
    finally:
        conn.close()


def add_usage(
    run_id: str,
    provider: str,
    model: str,
    input_tokens: int,
    output_tokens: int,
    cached_tokens: int,
    calc: dict,
) -> dict:
    """Сохранить usage + полный снапшот расчёта стоимости (`calc_meta`)."""
    conn = db.get_conn()
    try:
        usage_id = db.new_id()
        now = db.now_iso()
        conn.execute(
            "INSERT INTO usage_records (id, task_run_id, provider, model, input_tokens, "
            "output_tokens, cached_tokens, cost, currency, rate_rub, rate_date, rate_source, "
            "cost_rub, calc_meta, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                usage_id,
                run_id,
                provider,
                model,
                input_tokens,
                output_tokens,
                cached_tokens,
                "" if calc.get("cost") is None else str(calc["cost"]),
                calc.get("currency") or "",
                calc.get("rate_rub"),
                calc.get("rate_date") or "",
                calc.get("rate_source") or "",
                calc.get("cost_rub"),
                json.dumps(calc, ensure_ascii=False),
                now,
            ),
        )
        conn.commit()
        return {
            "id": usage_id,
            "task_run_id": run_id,
            "provider": provider,
            "model": model,
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "cached_tokens": cached_tokens,
            "cost": calc.get("cost"),
            "currency": calc.get("currency"),
            "rate_rub": calc.get("rate_rub"),
            "rate_date": calc.get("rate_date"),
            "rate_source": calc.get("rate_source"),
            "cost_rub": calc.get("cost_rub"),
            "calc_meta": calc,
            "created_at": now,
        }
    finally:
        conn.close()


def list_usage(conversation_id: str) -> list[dict]:
    """Все записи usage по беседе (через связанные task_runs)."""
    conn = db.get_conn()
    try:
        rows = conn.execute(
            "SELECT u.* FROM usage_records u "
            "JOIN task_runs t ON u.task_run_id = t.id "
            "WHERE t.conversation_id = ? ORDER BY u.created_at ASC",
            (conversation_id,),
        ).fetchall()
        return [_usage_to_dict(r) for r in rows]
    finally:
        conn.close()


def list_all_usage() -> list[dict]:
    """Все записи usage (для явного пересчёта истории)."""
    conn = db.get_conn()
    try:
        rows = conn.execute("SELECT * FROM usage_records ORDER BY created_at ASC").fetchall()
        return [_usage_to_dict(r) for r in rows]
    finally:
        conn.close()


def sum_cost_since(since_iso: str) -> float:
    """Сумма рассчитанной стоимости (USD) всех usage-записей с `since_iso`.

    Используется для месячного бюджета расходов на платные запросы.
    Записи без рассчитанной стоимости (`cost == ''`) не учитываются.
    """
    conn = db.get_conn()
    try:
        row = conn.execute(
            "SELECT COALESCE(SUM(CAST(cost AS REAL)), 0) AS s FROM usage_records "
            "WHERE cost != '' AND created_at >= ?",
            (since_iso,),
        ).fetchone()
        return float(row["s"] or 0)
    finally:
        conn.close()


def update_usage_calc(usage_id: str, calc: dict) -> None:
    """Перезаписать расчёт стоимости записи usage (явный пересчёт)."""
    conn = db.get_conn()
    try:
        conn.execute(
            "UPDATE usage_records SET cost=?, currency=?, rate_rub=?, rate_date=?, rate_source=?, "
            "cost_rub=?, calc_meta=? WHERE id=?",
            (
                "" if calc.get("cost") is None else str(calc["cost"]),
                calc.get("currency") or "",
                calc.get("rate_rub"),
                calc.get("rate_date") or "",
                calc.get("rate_source") or "",
                calc.get("cost_rub"),
                json.dumps(calc, ensure_ascii=False),
                usage_id,
            ),
        )
        conn.commit()
    finally:
        conn.close()


def _usage_to_dict(row) -> dict:
    d = _row_to_dict(row)
    meta = d.get("calc_meta")
    if isinstance(meta, str) and meta:
        try:
            d["calc_meta"] = json.loads(meta)
        except (ValueError, TypeError):
            d["calc_meta"] = {}
    else:
        d["calc_meta"] = {}
    return d


# ---------- Настройки ----------


def get_setting(key: str) -> str | None:
    conn = db.get_conn()
    try:
        row = conn.execute("SELECT value FROM app_settings WHERE key = ?", (key,)).fetchone()
        return row["value"] if row else None
    finally:
        conn.close()


def put_setting(key: str, value: str) -> None:
    conn = db.get_conn()
    try:
        conn.execute(
            "INSERT INTO app_settings (key, value) VALUES (?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (key, value),
        )
        conn.commit()
    finally:
        conn.close()


def get_settings() -> dict[str, str]:
    conn = db.get_conn()
    try:
        rows = conn.execute("SELECT key, value FROM app_settings").fetchall()
        return {r["key"]: r["value"] for r in rows}
    finally:
        conn.close()


def put_settings(values: dict[str, str]) -> dict[str, str]:
    conn = db.get_conn()
    try:
        for k, v in values.items():
            conn.execute(
                "INSERT INTO app_settings (key, value) VALUES (?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (k, v),
            )
        conn.commit()
        return get_settings()
    finally:
        conn.close()
