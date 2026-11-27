"""Расчёт стоимости запроса по фактическому usage, тарифу и курсу.

Приоритет источника тарифа:
  1) автоматически полученные тарифы DeepSeek (`app.pricing`, с пик/непик);
  2) ручной резервный тариф (плоский вход/выход/кэш, без пик/непик).

Курс рубля — автоматически полученный курс ЦБ РФ (USD/RUB) или ручной.
Если тариф модели или курс не заданы — «не рассчитано» (честный fallback).

Для каждого запроса сохраняется ПОЛНЫЙ снапшот расчёта (использованные ставки,
источник/дата тарифа, курс с датой/источником) — история не пересчитывается
автоматически при обновлении тарифов; пересчёт — отдельным явным действием.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone

from . import pricing
from . import repo

# Ручной резервный тариф (формат этапа 3A): {model: {input, output, cache, currency, source, updated}}.
MANUAL_TARIFFS_KEY = "deepseek_tariffs"
MANUAL_RATE_KEY = "ruble_rate"


def _load_json(key: str) -> dict:
    raw = repo.get_setting(key)
    if not raw:
        return {}
    try:
        val = json.loads(raw)
        return val if isinstance(val, dict) else {}
    except (ValueError, TypeError):
        return {}


# ---- ручной резерв (fallback) ----


def get_manual_tariffs() -> dict:
    return _load_json(MANUAL_TARIFFS_KEY)


def set_manual_tariff(model: str, tariff: dict) -> dict:
    tariffs = get_manual_tariffs()
    tariffs[model] = tariff
    repo.put_setting(MANUAL_TARIFFS_KEY, json.dumps(tariffs, ensure_ascii=False))
    return tariffs


def delete_manual_tariff(model: str) -> dict:
    tariffs = get_manual_tariffs()
    tariffs.pop(model, None)
    repo.put_setting(MANUAL_TARIFFS_KEY, json.dumps(tariffs, ensure_ascii=False))
    return tariffs


def get_manual_rate() -> dict | None:
    return _load_json(MANUAL_RATE_KEY) or None


def set_manual_rate(rate: dict) -> None:
    repo.put_setting(MANUAL_RATE_KEY, json.dumps(rate, ensure_ascii=False))


# ---- расчёт ----


def compute_cost(
    model: str,
    input_tokens: int,
    output_tokens: int,
    cached_tokens: int,
    at: datetime | None = None,
) -> dict:
    """Полный расчёт стоимости + снапшот использованных данных."""
    if at is None:
        at = datetime.now(timezone.utc)

    cache_hit = max(0, int(cached_tokens))
    cache_miss = max(0, int(input_tokens) - cache_hit)

    result: dict = {
        "model": model,
        "input_tokens": int(input_tokens),
        "output_tokens": int(output_tokens),
        "cached_tokens": cache_hit,
        "cache_miss_tokens": cache_miss,
        "calculated": False,
        "mode": None,
        "peak": None,
        "currency": None,
        "cost": None,
        "cost_rub": None,
        "tariff_input_miss": None,
        "tariff_input_hit": None,
        "tariff_output": None,
        "tariff_source": "",
        "tariff_date": "",
        "rate_rub": None,
        "rate_nominal": None,
        "rate_date": "",
        "rate_source": "",
    }

    # 1) автотарифы (пик/непик)
    pricing_snapshot = pricing.get_pricing()
    rates: dict | None = None
    if pricing_snapshot and model in pricing_snapshot.get("models", {}):
        peak = pricing.is_peak(at, pricing_snapshot)
        rates = pricing.resolve_rates(pricing_snapshot, model, peak)
        result["mode"] = "auto"
        result["peak"] = peak
        result["currency"] = pricing_snapshot.get("currency", "USD")
        result["tariff_source"] = pricing_snapshot.get("source", "")
        result["tariff_date"] = pricing_snapshot.get("fetched_at", "")
    else:
        # 2) ручной резервный тариф (плоский)
        manual = get_manual_tariffs().get(model)
        if manual:
            try:
                rates = {
                    "input_miss": float(manual.get("input", 0)),
                    "input_hit": float(manual.get("cache", 0) or manual.get("input", 0)),
                    "output": float(manual.get("output", 0)),
                }
            except (KeyError, TypeError, ValueError):
                rates = None
            result["mode"] = "manual"
            result["peak"] = None
            result["currency"] = manual.get("currency", "USD") if manual else None
            result["tariff_source"] = manual.get("source", "") if manual else ""
            result["tariff_date"] = manual.get("updated", "") if manual else ""

    if rates is None:
        return result

    cost = (
        cache_miss / 1_000_000 * rates["input_miss"]
        + cache_hit / 1_000_000 * rates["input_hit"]
        + int(output_tokens) / 1_000_000 * rates["output"]
    )
    result["cost"] = cost
    result["tariff_input_miss"] = rates["input_miss"]
    result["tariff_input_hit"] = rates["input_hit"]
    result["tariff_output"] = rates["output"]
    result["calculated"] = True

    # Курс рубля: авто (ЦБ) → ручной.
    cbr = pricing.get_cbr_rate()
    if cbr and cbr.get("vunit_rate"):
        try:
            vunit = float(cbr["vunit_rate"])
            result["cost_rub"] = cost * vunit
            result["rate_rub"] = vunit
            result["rate_nominal"] = cbr.get("nominal")
            result["rate_date"] = cbr.get("date", "")
            result["rate_source"] = cbr.get("source", "")
        except (TypeError, ValueError):
            pass
    else:
        manual_rate = get_manual_rate()
        if manual_rate and manual_rate.get("rate"):
            try:
                r = float(manual_rate["rate"])
                result["cost_rub"] = cost * r
                result["rate_rub"] = r
                result["rate_nominal"] = 1
                result["rate_date"] = manual_rate.get("date", "")
                result["rate_source"] = manual_rate.get("source", "")
            except (TypeError, ValueError):
                pass

    return result


# ---- пересчёт истории ----


def recalculate_all() -> int:
    """Явный пересчёт всех сохранённых usage по текущим тарифам/курсу.

    Пик/непик определяется по времени исходного запроса (created_at записи).
    Возвращает число пересчитанных записей.
    """
    records = repo.list_all_usage()
    count = 0
    for rec in records:
        at = _parse_created(rec.get("created_at"))
        cost = compute_cost(
            rec.get("model", ""),
            rec.get("input_tokens", 0),
            rec.get("output_tokens", 0),
            rec.get("cached_tokens", 0),
            at=at,
        )
        repo.update_usage_calc(rec["id"], cost)
        count += 1
    return count


def _parse_created(created_at: str) -> datetime:
    if not created_at:
        return datetime.now(timezone.utc)
    try:
        dt = datetime.fromisoformat(created_at)
    except ValueError:
        return datetime.now(timezone.utc)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt
