"""REST API (FastAPI). Все маршруты — под префиксом /api."""
from __future__ import annotations

import json
import re
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse

from . import artifact_service
from . import config
from . import db
from . import file_processor
from . import gate
from . import models
from . import repo
from . import schemas
from . import security
from . import usage
from . import pricing
from .providers import deepseek
from .providers.deepseek import DeepSeekError

agents_router = APIRouter(prefix="/agents", tags=["agents"])
conversations_router = APIRouter(prefix="/conversations", tags=["conversations"])
settings_router = APIRouter(prefix="/settings", tags=["settings"])
providers_router = APIRouter(prefix="/providers", tags=["providers"])
attachments_router = APIRouter(prefix="/attachments", tags=["attachments"])
artifacts_router = APIRouter(prefix="/artifacts", tags=["artifacts"])

# Технический лимит размера одного вложения (байт), можно переопределить в настройках.
DEFAULT_MAX_UPLOAD_BYTES = 25 * 1024 * 1024


def _max_upload_bytes() -> int:
    raw = repo.get_setting("max_upload_bytes")
    if raw:
        try:
            return max(1024, int(raw))
        except (TypeError, ValueError):
            pass
    return DEFAULT_MAX_UPLOAD_BYTES


def _safe_basename(name: str) -> str:
    """Только имя файла без пути (защита от обхода каталогов)."""
    return Path((name or "").replace("\\", "/")).name


def _safe_suffix(name: str) -> str:
    """Расширение, очищенное до безопасных символов."""
    suffix = Path(_safe_basename(name)).suffix.lower()
    return re.sub(r"[^a-z0-9.]", "", suffix)[:16]


# python-multipart нужен для multipart/form-data (загрузка файлов).
# Если он не установлен — приложение работает, но маршрут загрузки не регистрируется.
try:
    import multipart  # noqa: F401

    _MULTIPART_AVAILABLE = True
except ImportError:
    _MULTIPART_AVAILABLE = False


# ---------- Агенты ----------


@agents_router.get("", response_model=list[schemas.Agent])
def list_agents():
    return repo.list_agents()


@agents_router.post("", response_model=schemas.Agent, status_code=201, dependencies=[Depends(gate.require_admin)])
def create_agent(payload: schemas.AgentCreate):
    return repo.create_agent(payload.model_dump())


@agents_router.get("/{agent_id}", response_model=schemas.Agent)
def get_agent(agent_id: str):
    agent = repo.get_agent(agent_id)
    if agent is None:
        raise HTTPException(status_code=404, detail="Агент не найден")
    return agent


@agents_router.put("/{agent_id}", response_model=schemas.Agent, dependencies=[Depends(gate.require_admin)])
def update_agent(agent_id: str, payload: schemas.AgentUpdate):
    updated = repo.update_agent(agent_id, payload.model_dump(exclude_none=True))
    if updated is None:
        raise HTTPException(status_code=404, detail="Агент не найден")
    return updated


@agents_router.delete("/{agent_id}", status_code=204, dependencies=[Depends(gate.require_admin)])
def delete_agent(agent_id: str):
    if not repo.delete_agent(agent_id):
        raise HTTPException(status_code=404, detail="Агент не найден")


# ---------- Беседы ----------


@conversations_router.get("", response_model=list[schemas.Conversation])
def list_conversations(agent_id: str | None = None):
    return repo.list_conversations(agent_id)


@conversations_router.post("", response_model=schemas.Conversation, status_code=201)
def create_conversation(payload: schemas.ConversationCreate):
    if repo.get_agent(payload.agent_id) is None:
        raise HTTPException(status_code=404, detail="Агент не найден")
    return repo.create_conversation(payload.agent_id, payload.title)


@conversations_router.get("/{conversation_id}", response_model=schemas.Conversation)
def get_conversation(conversation_id: str):
    conv = repo.get_conversation(conversation_id)
    if conv is None:
        raise HTTPException(status_code=404, detail="Беседа не найдена")
    return conv


@conversations_router.get("/{conversation_id}/messages", response_model=list[schemas.Message])
def list_messages(conversation_id: str):
    msgs = repo.list_messages(conversation_id)
    for m in msgs:
        m["attachments"] = repo.list_attachments_for_message(m["id"])
    return msgs


@conversations_router.get("/{conversation_id}/attachments", response_model=list[schemas.Attachment])
def list_conversation_attachments(conversation_id: str):
    if repo.get_conversation(conversation_id) is None:
        raise HTTPException(status_code=404, detail="Беседа не найдена")
    return repo.list_attachments(conversation_id)


@conversations_router.post(
    "/{conversation_id}/messages",
    response_model=schemas.SendResult,
    dependencies=[Depends(gate.limit_paid)],
)
def send_message(conversation_id: str, payload: schemas.MessageCreate):
    conv = repo.get_conversation(conversation_id)
    if conv is None:
        raise HTTPException(status_code=404, detail="Беседа не найдена")

    content = payload.content.strip()
    attachment_ids = payload.attachment_ids or []

    if not content and not attachment_ids:
        raise HTTPException(status_code=400, detail="Пустое сообщение")

    agent = repo.get_agent(conv["agent_id"])
    if agent is None:
        raise HTTPException(status_code=404, detail="Агент не найден")

    # Сообщение пользователя сохраняется всегда.
    user_message = repo.add_message(conversation_id, "user", content, status="")

    # Привязываем вложения к сообщению и извлекаем текстовое содержимое.
    attachment_blocks: list[str] = []
    extraction_warnings: list[str] = []
    if attachment_ids:
        repo.link_attachments_to_message(user_message["id"], attachment_ids)
        for att_id in attachment_ids:
            att = repo.get_attachment(att_id)
            if att is None:
                continue
            path = db.attachments_dir() / att["stored_name"]
            if path.is_file():
                r = file_processor.extract_text(path, att["original_name"])
            else:
                r = {"text": "", "supported": False, "handler": None, "note": "файл отсутствует на диске"}
            attachment_blocks.append(_format_attachment_block(att, r))
            if r.get("note"):
                extraction_warnings.append(f"{att['original_name']}: {r['note']}")

    provider = agent.get("provider", "")
    model = agent.get("model", "")

    # Агент не настроен на DeepSeek — без имитации ИИ.
    if provider != "deepseek" or not model:
        return schemas.SendResult(
            message=schemas.Message(**user_message),
            ai_available=False,
            note="Агент не настроен на DeepSeek (провайдер/модель не выбраны). Ответ недоступен.",
        )

    api_key = security.load_key("deepseek")
    if not api_key:
        if config.demo_mode():
            return _demo_response(conversation_id, user_message, content)
        return schemas.SendResult(
            message=schemas.Message(**user_message),
            ai_available=False,
            note="API-ключ DeepSeek не настроен. Добавьте ключ в разделе "
            "«Настройки → Провайдеры → DeepSeek».",
        )

    # Платные обращения ограничиваются месячным бюджетом (частота — зависимостью
    # gate.limit_paid на маршруте).
    gate.enforce_spend_cap()

    # Сборка контекста: системные инструкции агента + история + новое сообщение
    # (+ извлечённое содержимое вложений).
    history = repo.list_messages(conversation_id)
    messages = _build_messages(agent, history, attachment_blocks)

    run = repo.create_task_run(conversation_id, conv["agent_id"], provider, model)
    try:
        answer, artifacts, usage_agg, duration_ms = _run_tool_loop(
            api_key, model, messages, conversation_id, conv["agent_id"], run["id"]
        )
    except DeepSeekError as e:
        repo.finish_task_run(run["id"], "error")
        repo.add_message(conversation_id, "agent", "", status="error")
        return schemas.SendResult(
            message=schemas.Message(**user_message),
            ai_available=True,
            note=_error_note(e),
        )

    assistant = repo.add_message(conversation_id, "agent", answer, status="completed")
    repo.finish_task_run(run["id"], "completed")

    # Привязываем сформированные файлы к ответу агента.
    artifact_ids = [a["id"] for a in artifacts]
    if artifact_ids:
        repo.link_artifacts_to_message(assistant["id"], artifact_ids)
        for a in artifacts:
            a["message_id"] = assistant["id"]

    usage_data = usage_agg
    cost = usage.compute_cost(
        model,
        usage_data["input_tokens"],
        usage_data["output_tokens"],
        usage_data["cached_tokens"],
    )
    repo.add_usage(
        run["id"],
        provider,
        model,
        usage_data["input_tokens"],
        usage_data["output_tokens"],
        usage_data["cached_tokens"],
        cost,
    )

    return schemas.SendResult(
        message=schemas.Message(**assistant),
        ai_available=True,
        note=_extraction_note(extraction_warnings),
        artifacts=[schemas.Artifact(**a) for a in artifacts],
        usage=schemas.Usage(
            input_tokens=usage_data["input_tokens"],
            output_tokens=usage_data["output_tokens"],
            cached_tokens=usage_data["cached_tokens"],
            duration_ms=duration_ms,
            calculated=cost["calculated"],
            peak=cost["peak"],
            currency=cost["currency"],
            cost=cost["cost"],
            cost_rub=cost["cost_rub"],
            tariff_input_miss=cost["tariff_input_miss"],
            tariff_input_hit=cost["tariff_input_hit"],
            tariff_output=cost["tariff_output"],
            tariff_source=cost["tariff_source"],
            tariff_date=cost["tariff_date"],
            rate_rub=cost["rate_rub"],
            rate_nominal=cost["rate_nominal"],
            rate_date=cost["rate_date"],
            rate_source=cost["rate_source"],
        ),
    )


# ---------- Настройки ----------


@settings_router.get("", response_model=dict[str, str])
def get_settings():
    return repo.get_settings()


@settings_router.put("", response_model=dict[str, str], dependencies=[Depends(gate.require_admin)])
def put_settings(payload: schemas.SettingsPayload):
    return repo.put_settings(payload.values)


api_router = APIRouter(prefix="/api")
api_router.include_router(agents_router)
api_router.include_router(conversations_router)
api_router.include_router(settings_router)
api_router.include_router(providers_router)
api_router.include_router(attachments_router)
api_router.include_router(artifacts_router)


# Каталог моделей (для выпадающего списка в форме агента).
@api_router.get("/models")
def get_models():
    return {
        "providers": models.PROVIDERS,
        "models": models.MODELS,
        "defaults": models.DEFAULT_MODEL,
        "updated_at": models.CHECK_DATE,
    }


# ---------- Провайдер DeepSeek ----------


def _deepseek_status() -> dict:
    """Текущее состояние подключения DeepSeek (без раскрытия ключа)."""
    configured = security.has_key("deepseek")
    status = {
        "provider": "deepseek",
        "configured": configured,
        "connected": False,
        "models": [],
        "error": "",
    }
    if not configured:
        return status
    api_key = security.load_key("deepseek")
    if api_key is None:
        status["error"] = "Ключ сохранён, но не удалось расшифровать (другой пользователь/машина)."
        return status
    try:
        status["models"] = deepseek.list_models(api_key)
        status["connected"] = True
    except DeepSeekError as e:
        status["error"] = str(e)
    return status


@providers_router.get("/deepseek/status", response_model=schemas.ProviderStatus)
def deepseek_status():
    return _deepseek_status()


@providers_router.post("/deepseek/key", response_model=schemas.ProviderStatus, dependencies=[Depends(gate.require_admin)])
def deepseek_set_key(payload: schemas.ProviderKeyPayload):
    api_key = payload.api_key.strip()
    if not api_key:
        raise HTTPException(status_code=400, detail="Ключ не может быть пустым.")
    if not security.supports_local_storage():
        raise HTTPException(
            status_code=400,
            detail="На этой системе ключ задаётся переменной окружения "
            "DEEPSEEK_API_KEY (Railway secret), а не через интерфейс.",
        )
    security.save_key("deepseek", api_key)
    # Сразу проверяем соединение (GET /models — без платной генерации).
    status = _deepseek_status()
    return schemas.ProviderStatus(**status)


@providers_router.post("/deepseek/test", response_model=schemas.ProviderStatus, dependencies=[Depends(gate.require_admin)])
def deepseek_test():
    if not security.has_key("deepseek"):
        raise HTTPException(status_code=400, detail="API-ключ не задан.")
    status = _deepseek_status()
    return schemas.ProviderStatus(**status)


@providers_router.delete("/deepseek/key", response_model=schemas.ProviderStatus, dependencies=[Depends(gate.require_admin)])
def deepseek_delete_key():
    security.delete_key("deepseek")
    return schemas.ProviderStatus(provider="deepseek", configured=False)


# ---------- Тарифы и курс (авто + ручной резерв) ----------


@settings_router.get("/pricing-status")
def pricing_status():
    """Статус авто-обновления тарифов и курса (даты, признак устаревания)."""
    p = pricing.get_pricing()
    r = pricing.get_cbr_rate()
    return {
        "tariffs": {
            "updated_at": p.get("fetched_at", ""),
            "stale": p.get("stale", False),
            "error": p.get("last_error", ""),
            "source": p.get("source", ""),
        },
        "rate": {
            "updated_at": r.get("fetched_at", ""),
            "stale": r.get("stale", False),
            "error": r.get("last_error", ""),
            "source": r.get("source", ""),
            "date": r.get("date", ""),
            "nominal": r.get("nominal"),
            "vunit_rate": r.get("vunit_rate"),
        },
    }


@settings_router.post("/refresh-pricing", dependencies=[Depends(gate.require_admin)])
def refresh_pricing():
    """Обновить тарифы DeepSeek с официальной страницы."""
    result = pricing.refresh_pricing()
    snap = result.get("snapshot", {})
    return {
        "ok": result["ok"],
        "error": result["error"],
        "updated_at": snap.get("fetched_at", ""),
        "stale": snap.get("stale", False),
        "source": snap.get("source", ""),
        "models": snap.get("models", {}),
    }


@settings_router.post("/refresh-rate", dependencies=[Depends(gate.require_admin)])
def refresh_rate():
    """Обновить курс USD/RUB с сайта ЦБ РФ."""
    result = pricing.refresh_cbr_rate()
    snap = result.get("snapshot", {})
    return {
        "ok": result["ok"],
        "error": result["error"],
        "updated_at": snap.get("fetched_at", ""),
        "stale": snap.get("stale", False),
        "date": snap.get("date", ""),
        "nominal": snap.get("nominal"),
        "vunit_rate": snap.get("vunit_rate"),
    }


@settings_router.post("/recalculate", dependencies=[Depends(gate.require_admin)])
def recalculate():
    """Явный пересчёт истории по текущим тарифам и курсу."""
    count = usage.recalculate_all()
    return {"recalculated": count}


@settings_router.get("/tariffs")
def get_manual_tariffs():
    return usage.get_manual_tariffs()


@settings_router.put("/tariffs", dependencies=[Depends(gate.require_admin)])
def put_manual_tariff(payload: schemas.TariffPayload):
    if payload.input < 0 or payload.output < 0 or payload.cache < 0:
        raise HTTPException(status_code=400, detail="Тарифы не могут быть отрицательными.")
    tariff = {
        "input": payload.input,
        "output": payload.output,
        "cache": payload.cache,
        "currency": payload.currency or "USD",
        "source": payload.source,
        "updated": payload.updated,
    }
    return usage.set_manual_tariff(payload.model, tariff)


@settings_router.delete("/tariffs/{model}", dependencies=[Depends(gate.require_admin)])
def delete_manual_tariff(model: str):
    return usage.delete_manual_tariff(model)


@settings_router.get("/rate")
def get_manual_rate():
    return usage.get_manual_rate() or {}


@settings_router.put("/rate", dependencies=[Depends(gate.require_admin)])
def put_manual_rate(payload: schemas.RatePayload):
    if payload.rate <= 0:
        raise HTTPException(status_code=400, detail="Курс должен быть положительным.")
    data = {"rate": payload.rate, "date": payload.date, "source": payload.source}
    usage.set_manual_rate(data)
    return data


# ---------- Вложения ----------


if _MULTIPART_AVAILABLE:

    @attachments_router.post("", response_model=list[schemas.Attachment], status_code=201)
    async def upload_attachments(
        conversation_id: str = Form(...),
        files: list[UploadFile] = File(...),
    ):
        if repo.get_conversation(conversation_id) is None:
            raise HTTPException(status_code=404, detail="Беседа не найдена")

        max_bytes = _max_upload_bytes()
        db.attachments_dir().mkdir(parents=True, exist_ok=True)

        results: list[schemas.Attachment] = []
        for f in files:
            original_name = _safe_basename(f.filename or "file")
            data = await f.read()
            if not data:
                raise HTTPException(status_code=400, detail=f"Файл «{original_name}» пуст.")
            if len(data) > max_bytes:
                raise HTTPException(
                    status_code=413,
                    detail=f"Файл «{original_name}» слишком большой "
                    f"(лимит {max_bytes // (1024 * 1024)} МБ).",
                )
            stored_name = db.new_id() + _safe_suffix(original_name)
            (db.attachments_dir() / stored_name).write_bytes(data)
            att = repo.create_attachment(
                conversation_id,
                original_name,
                stored_name,
                len(data),
                f.content_type or _guess_mime(original_name),
            )
            results.append(schemas.Attachment(**att))
        return results

else:

    @attachments_router.post("", status_code=503)
    async def upload_attachments_unavailable():
        raise HTTPException(
            status_code=503,
            detail="Загрузка файлов недоступна: установите python-multipart "
            "(pip install python-multipart).",
        )


@attachments_router.get("/{attachment_id}")
def download_attachment(attachment_id: str):
    att = repo.get_attachment(attachment_id)
    if att is None:
        raise HTTPException(status_code=404, detail="Вложение не найдено")
    path = db.attachments_dir() / att["stored_name"]
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Файл вложения отсутствует на диске")
    return FileResponse(str(path), filename=att["original_name"])


@attachments_router.delete("/{attachment_id}", status_code=204, dependencies=[Depends(gate.require_admin)])
def delete_attachment(attachment_id: str):
    att = repo.delete_attachment(attachment_id)
    if att is None:
        raise HTTPException(status_code=404, detail="Вложение не найдено")
    path = db.attachments_dir() / att["stored_name"]
    try:
        path.unlink(missing_ok=True)
    except OSError:
        pass


# ---------- Артефакты (сформированные файлы) ----------


@conversations_router.get("/{conversation_id}/artifacts", response_model=list[schemas.Artifact])
def list_conversation_artifacts(conversation_id: str):
    if repo.get_conversation(conversation_id) is None:
        raise HTTPException(status_code=404, detail="Беседа не найдена")
    return repo.list_artifacts(conversation_id)


@artifacts_router.get("/{artifact_id}")
def download_artifact(artifact_id: str):
    art = repo.get_artifact(artifact_id)
    if art is None:
        raise HTTPException(status_code=404, detail="Артефакт не найден")
    path = db.artifacts_dir() / art["path"]
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Файл артефакта отсутствует на диске")
    return FileResponse(str(path), filename=art["name"])


@artifacts_router.delete("/{artifact_id}", status_code=204, dependencies=[Depends(gate.require_admin)])
def delete_artifact(artifact_id: str):
    art = repo.delete_artifact(artifact_id)
    if art is None:
        raise HTTPException(status_code=404, detail="Артефакт не найден")
    path = db.artifacts_dir() / art["path"]
    try:
        path.unlink(missing_ok=True)
    except OSError:
        pass


@conversations_router.post("/{conversation_id}/export", response_model=schemas.Artifact)
def export_message(conversation_id: str, payload: schemas.ExportPayload):
    """«Сохранить как…» — экспорт существующего сообщения в выбранный формат."""
    conv = repo.get_conversation(conversation_id)
    if conv is None:
        raise HTTPException(status_code=404, detail="Беседа не найдена")
    msg = repo.get_message(payload.message_id)
    if msg is None or msg["conversation_id"] != conversation_id:
        raise HTTPException(status_code=404, detail="Сообщение не найдено")

    fmt = payload.format.strip().lower()
    spec = {
        "format": fmt,
        "filename": f"response_{msg['id'][:8]}",
        "paragraphs": [msg["content"]],
    }
    try:
        art = artifact_service.build_artifact(
            conversation_id, msg["id"], conv["agent_id"], None, spec
        )
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=422, detail=f"Не удалось создать файл: {e}")
    return schemas.Artifact(**art)


# ---------- Вспомогательное ----------


def _guess_mime(name: str) -> str:
    ext = _safe_suffix(name)
    return {
        ".txt": "text/plain", ".md": "text/markdown", ".json": "application/json",
        ".csv": "text/csv", ".tsv": "text/tab-separated-values",
        ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        ".xlsm": "application/vnd.ms-excel.sheet.macroEnabled.12",
        ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        ".pdf": "application/pdf",
        ".pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
        ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
    }.get(ext, "application/octet-stream")


def _format_attachment_block(att: dict, r: dict) -> str:
    name = att["original_name"]
    if r.get("supported"):
        return f"[Вложение: {name}]\n{r['text']}\n[Конец вложения: {name}]"
    return f"[Вложение: {name}]\n({r.get('note', 'анализ не поддерживается')})"


def _extraction_note(warnings: list[str]) -> str:
    if not warnings:
        return ""
    return "По вложениям: " + "; ".join(warnings)


def _build_messages(
    agent: dict, history: list[dict], attachment_blocks: list[str] | None = None
) -> list[dict]:
    """Системные инструкции + история беседы (user/assistant) для API.

    Если заданы attachment_blocks, они добавляются к последнему сообщению
    пользователя (в модель передаётся извлечённое содержимое, а не имена файлов).
    """
    messages: list[dict] = []
    instructions = (agent.get("system_instructions") or "").strip()
    if instructions:
        messages.append({"role": "system", "content": instructions})
    last_user_index = -1
    for m in history:
        if m["role"] == "user":
            messages.append({"role": "user", "content": m["content"]})
            last_user_index = len(messages) - 1
        elif m["role"] == "agent" and m["content"]:
            messages.append({"role": "assistant", "content": m["content"]})
    if attachment_blocks and last_user_index >= 0:
        base = messages[last_user_index]["content"]
        blocks_text = "\n\n".join(attachment_blocks)
        messages[last_user_index]["content"] = (base + "\n\n" + blocks_text) if base else blocks_text
    return messages


def _run_tool_loop(
    api_key: str,
    model: str,
    messages: list[dict],
    conversation_id: str,
    agent_id: str,
    run_id: str,
    max_iterations: int = 3,
) -> tuple[str, list[dict], dict, int]:
    """Цикл вызова инструментов (function calling).

    Возвращает (answer, artifacts, usage_agg, duration_ms). Созданные файлы
    сохраняются через artifact_service; модель подтверждает результат ответом.
    """
    artifacts: list[dict] = []
    usage_agg = {"input_tokens": 0, "output_tokens": 0, "cached_tokens": 0}
    duration_ms = 0
    answer = ""
    tools = [artifact_service.CREATE_FILE_TOOL]

    for _ in range(max_iterations):
        result = deepseek.chat_completion(api_key, model, messages, tools=tools)
        u = result["usage"]
        usage_agg["input_tokens"] += u["input_tokens"]
        usage_agg["output_tokens"] += u["output_tokens"]
        usage_agg["cached_tokens"] += u["cached_tokens"]
        duration_ms += result["duration_ms"]

        tool_calls = result["tool_calls"]
        if not tool_calls:
            answer = result["content"]
            break

        messages.append({
            "role": "assistant",
            "content": result["content"] or "",
            "tool_calls": tool_calls,
        })
        for tc in tool_calls:
            fn = tc.get("function") or {}
            name = fn.get("name")
            arguments = fn.get("arguments") or "{}"
            if name == "create_file":
                try:
                    spec = json.loads(arguments) if isinstance(arguments, str) else arguments
                    art = artifact_service.build_artifact(
                        conversation_id, None, agent_id, run_id, spec
                    )
                    artifacts.append(art)
                    tool_content = json.dumps(
                        {"ok": True, "file": art["name"], "size": art["size_bytes"]},
                        ensure_ascii=False,
                    )
                except Exception as e:  # noqa: BLE001 — ошибку возвращаем модели
                    tool_content = json.dumps({"ok": False, "error": str(e)}, ensure_ascii=False)
            else:
                tool_content = json.dumps(
                    {"ok": False, "error": f"неизвестный инструмент: {name}"},
                    ensure_ascii=False,
                )
            messages.append({
                "role": "tool",
                "tool_call_id": tc.get("id", ""),
                "content": tool_content,
            })

    return answer, artifacts, usage_agg, duration_ms


def _demo_response(
    conversation_id: str, user_message: dict, content: str
) -> schemas.SendResult:
    """Демонстрационный ответ без обращения к API (режим AGENTHUB_DEMO_MODE).

    Ответ отчётливо помечен как демонстрация; usage/стоимость не фиксируются,
    поскольку реального вызова модели не было.
    """
    answer = (
        "[Демонстрационный режим]\n"
        "Реальная модель не вызывалась — API-ключ не настроен. Ваш запрос сохранён: "
        f"«{content}».\n\n"
        "Это пример ответа платформы. Подключите DEEPSEEK_API_KEY, чтобы получать "
        "настоящие ответы модели DeepSeek."
    )
    assistant = repo.add_message(conversation_id, "agent", answer, status="completed")
    return schemas.SendResult(
        message=schemas.Message(**assistant),
        ai_available=True,
        demo=True,
        note="Демонстрационный режим: ответ сгенерирован без обращения к API.",
    )


def _error_note(e: DeepSeekError) -> str:
    if e.kind == "auth":
        return "Ошибка авторизации DeepSeek (401/403). Проверьте API-ключ."
    if e.kind == "rate_limit":
        return "Превышен лимит запросов DeepSeek (429). Повторите позже."
    if e.kind == "server":
        return "Ошибка сервера DeepSeek. Повторите позже."
    if e.kind == "network":
        return f"Нет соединения с DeepSeek API: {e}"
    return f"Ошибка DeepSeek API: {e}"
