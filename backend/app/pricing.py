"""Автоматическое получение и хранение тарифов DeepSeek и курса ЦБ РФ.

Источники (официальные):
- Тарифы DeepSeek: https://api-docs.deepseek.com/quick_start/pricing/
- Курс USD/RUB:     https://www.cbr.ru/scripts/XML_daily.asp

Тарифы DeepSeek — за 1 000 000 токенов, в USD, по трём категориям:
  - входные токены БЕЗ кэша (cache miss),
  - входные токены ИЗ кэша (cache hit),
  - выходные токены (output),
каждая — в пиковом и непиковом тарифе.

Пиковые часы (из официальной страницы): 01:00–04:00 и 06:00–10:00 UTC по будням
(пн–пт), кроме китайских государственных праздников (опубликованное исключение).
Непик = половина пикового тарифа; все прочие часы, выходные и праздники — непик.

Парсинг HTML-таблицы страницы хрупкий, поэтому при любой ошибке сохраняется
последняя подтверждённая версия, а статус помечается устаревшим (stale).
"""
from __future__ import annotations

import json
import logging
import re
import socket
import ssl
import urllib.error
import urllib.request
from datetime import datetime, timezone
from html.parser import HTMLParser
from xml.etree import ElementTree

from . import repo

logger = logging.getLogger("agenthub.pricing")

PRICING_URL = "https://api-docs.deepseek.com/quick_start/pricing/"
CBR_URL = "https://www.cbr.ru/scripts/XML_daily.asp"

PRICING_KEY = "deepseek_pricing"
CBR_KEY = "cbr_rate"

TIMEOUT_S = 30.0

# Пиковые часы UTC [начало, конец) — опубликовано на странице тарифов.
PEAK_HOURS = [(1, 4), (6, 10)]  # 01:00–04:00 и 06:00–10:00 UTC
PEAK_WEEKDAYS = [0, 1, 2, 3, 4]  # Monday=0 .. Friday=4


class PricingError(Exception):
    """Ошибка загрузки/разбора данных с указанием категории.

    kind: network | http | ssl | timeout | parse | save | unexpected
    """

    def __init__(self, kind: str, message: str):
        super().__init__(message)
        self.kind = kind


def _http_get(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "AgentHub/0.1"})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT_S) as resp:
            return resp.read()
    except urllib.error.HTTPError as e:
        raise PricingError("http", f"HTTP {e.code} {e.reason} ({url})") from e
    except urllib.error.URLError as e:
        reason = getattr(e, "reason", e)
        low = str(reason).lower()
        if isinstance(reason, ssl.SSLError) or "ssl" in low or "certificate" in low:
            raise PricingError("ssl", f"ошибка SSL/TLS: {reason}") from e
        raise PricingError("network", f"сетевая ошибка: {reason}") from e
    except (socket.timeout, TimeoutError) as e:
        raise PricingError("timeout", f"тайм-аут запроса ({TIMEOUT_S} с)") from e
    except OSError as e:
        raise PricingError("network", f"ошибка соединения: {e}") from e


def _decode(raw: bytes) -> str:
    m = re.search(rb"encoding=[\"']([^\"']+)[\"']", raw[:300])
    enc = m.group(1).decode("ascii") if m else "utf-8"
    try:
        return raw.decode(enc)
    except (LookupError, UnicodeDecodeError):
        return raw.decode("utf-8", "replace")


def _to_float(s: str) -> float | None:
    s = s.strip().replace("$", "").replace(",", "").replace("\u00a0", "").replace(" ", "")
    if not s:
        return None
    try:
        return float(s)
    except ValueError:
        return None


# --------------------------------------------------------------------------- #
# Парсинг тарифов DeepSeek                                                     #
# --------------------------------------------------------------------------- #


class _TableExtractor(HTMLParser):
    """Извлекает таблицы как плоские списки ячеек (в порядке чтения).

    rowspan/colspan игнорируются — объединённая ячейка встречается один раз,
    что корректно для последующего конечного автомата по категориям/пик-непик.
    """

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.tables: list[list[str]] = []
        self._table_cells: list[str] | None = None
        self._cell: list[str] | None = None

    def handle_starttag(self, tag: str, attrs) -> None:
        if tag == "table":
            self._table_cells = []
        elif tag in ("td", "th") and self._table_cells is not None:
            self._cell = []

    def handle_data(self, data: str) -> None:
        if self._cell is not None:
            self._cell.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag in ("td", "th") and self._cell is not None:
            self._table_cells.append(" ".join("".join(self._cell).split()))
            self._cell = None
        elif tag == "table" and self._table_cells is not None:
            self.tables.append(self._table_cells)
            self._table_cells = None


def _extract_tables(html_text: str) -> list[list[str]]:
    parser = _TableExtractor()
    parser.feed(html_text)
    return parser.tables


def parse_deepseek_pricing(html_text: str) -> dict:
    """Разобрать таблицу тарифов. Возвращает структурированный снапшот."""
    tables = _extract_tables(html_text)
    pricing_cells: list[str] | None = None
    for cells in tables:
        joined = " ".join(cells).lower()
        if "deepseek-flash" in joined and "deepseek-v4-pro" in joined and "pricing" in joined:
            pricing_cells = cells
            break
    if pricing_cells is None:
        raise ValueError("таблица тарифов не найдена на странице")

    # Состояние: текущая категория и пик/непик переносятся через объединённые
    # ячейки (rowspan), поэтому идём по плоскому списку ячеек.
    groups: dict[tuple[str, bool], list[float]] = {}
    category: str | None = None
    peak: bool | None = None
    for cell in pricing_cells:
        up = cell.upper().strip()
        if "CACHE HIT" in up:
            category = "cache_hit"
        elif "CACHE MISS" in up:
            category = "cache_miss"
        elif "OUTPUT" in up and "TOKENS" in up:
            category = "output"
        if "OFF-PEAK" in up:
            peak = False
        elif "PEAK" in up:
            peak = True
        # Цена — только ячейка со знаком валюты «$» (числа без «$», например
        # лимиты конкурентности 2500/500, не являются ценами).
        value = _to_float(cell) if "$" in cell else None
        if value is not None and category is not None and peak is not None:
            groups.setdefault((category, peak), []).append(value)

    models = ["deepseek-flash", "deepseek-v4-pro"]
    result_models: dict[str, dict] = {}
    for category in ("cache_hit", "cache_miss", "output"):
        for peak_flag in (False, True):
            key = (category, peak_flag)
            values = groups.get(key, [])
            if len(values) != len(models):
                raise ValueError(f"неверное число значений для {category} peak={peak_flag}: {values}")
            for idx, model in enumerate(models):
                result_models.setdefault(model, {})
                result_models[model].setdefault(category, {})
                result_models[model][category]["off_peak" if not peak_flag else "peak"] = values[idx]

    # Санитарная проверка: непик = половина пика, все значения положительны.
    for model in models:
        for category in ("cache_hit", "cache_miss", "output"):
            p = result_models[model][category]["peak"]
            op = result_models[model][category]["off_peak"]
            if p <= 0 or op <= 0:
                raise ValueError(f"нулевая/отрицательная цена для {model} {category}")
            if abs(op - p / 2) > 1e-9:
                raise ValueError(f"непик не равен половине пика для {model} {category}: {op} vs {p/2}")

    return {
        "models": result_models,
        "currency": "USD",
        "peak_hours": [list(h) for h in PEAK_HOURS],
        "peak_weekdays": list(PEAK_WEEKDAYS),
        "holidays": [],  # китайские гос. праздники (исключения) — заполняются отдельно
        "holidays_source": "",
    }


# --------------------------------------------------------------------------- #
# Парсинг курса ЦБ РФ                                                         #
# --------------------------------------------------------------------------- #


def parse_cbr_rate(xml_text: str) -> dict:
    root = ElementTree.fromstring(xml_text)
    effective_date = root.get("Date", "")
    for valute in root.findall("Valute"):
        if valute.findtext("CharCode") == "USD":
            nominal = int(float(valute.findtext("Nominal", "1")))
            value_str = valute.findtext("Value", "0").replace(",", ".")
            value = float(value_str)
            vunit_str = (valute.findtext("VunitRate") or value_str).replace(",", ".")
            vunit = float(vunit_str)
            return {
                "char_code": "USD",
                "nominal": nominal,
                "value": value,
                "vunit_rate": vunit,
                "date": effective_date,  # дата действия курса (атрибут Date у ValCurs)
            }
    raise ValueError("валюта USD не найдена в ответе ЦБ РФ")


# --------------------------------------------------------------------------- #
# Получение и хранение                                                        #
# --------------------------------------------------------------------------- #


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def fetch_pricing() -> dict:
    """Скачать и разобрать актуальные тарифы. Бросает PricingError при ошибке."""
    html = _decode(_http_get(PRICING_URL))
    try:
        snapshot = parse_deepseek_pricing(html)
    except PricingError:
        raise
    except Exception as e:  # noqa: BLE001
        raise PricingError("parse", f"ошибка разбора страницы: {e}") from e
    snapshot["source"] = PRICING_URL
    snapshot["fetched_at"] = _now_iso()
    snapshot["stale"] = False
    snapshot["last_error"] = ""
    return snapshot


def fetch_cbr_rate() -> dict:
    """Скачать и разобрать курс USD/RUB. Бросает PricingError при ошибке."""
    xml = _decode(_http_get(CBR_URL))
    try:
        data = parse_cbr_rate(xml)
    except Exception as e:  # noqa: BLE001
        raise PricingError("parse", f"ошибка разбора XML ЦБ: {e}") from e
    data["source"] = CBR_URL
    data["fetched_at"] = _now_iso()
    data["stale"] = False
    data["last_error"] = ""
    return data


def _load(key: str) -> dict:
    raw = repo.get_setting(key)
    if not raw:
        return {}
    try:
        val = json.loads(raw)
        return val if isinstance(val, dict) else {}
    except (ValueError, TypeError):
        return {}


def _save(key: str, data: dict) -> None:
    repo.put_setting(key, json.dumps(data, ensure_ascii=False))


def get_pricing() -> dict:
    """Текущий подтверждённый снапшот тарифов (может быть пустым)."""
    return _load(PRICING_KEY)


def get_cbr_rate() -> dict:
    """Текущий подтверждённый курс ЦБ (может быть пустым)."""
    return _load(CBR_KEY)


def _mark_stale(key: str, message: str) -> None:
    data = _load(key)
    if data:
        data["stale"] = True
        data["last_error"] = message[:400]
        try:
            _save(key, data)
        except Exception:  # noqa: BLE001
            logger.exception("не удалось пометить данные устаревшими")


def refresh_pricing() -> dict:
    """Обновить тарифы. Возвращает {ok, error, snapshot}.

    Ошибка не скрывается: при сбое возвращается понятная причина, а прошлая
    подтверждённая версия помечается stale (если она была).
    """
    try:
        snapshot = fetch_pricing()
    except PricingError as e:
        logger.warning("не удалось обновить тарифы DeepSeek: [%s] %s", e.kind, e)
        _mark_stale(PRICING_KEY, str(e))
        return {"ok": False, "error": f"{e.kind}: {e}", "snapshot": get_pricing()}
    except Exception as e:  # noqa: BLE001
        logger.exception("непредвиденная ошибка обновления тарифов DeepSeek")
        _mark_stale(PRICING_KEY, str(e))
        return {"ok": False, "error": f"unexpected: {e}", "snapshot": get_pricing()}
    try:
        _save(PRICING_KEY, snapshot)
    except Exception as e:  # noqa: BLE001
        logger.exception("не удалось сохранить тарифы DeepSeek")
        return {"ok": False, "error": f"save: {e}", "snapshot": get_pricing()}
    logger.info(
        "тарифы DeepSeek обновлены: %d моделей (источник %s)",
        len(snapshot.get("models", {})),
        snapshot.get("source", ""),
    )
    return {"ok": True, "error": "", "snapshot": snapshot}


def refresh_cbr_rate() -> dict:
    """Обновить курс ЦБ. Возвращает {ok, error, snapshot} (ошибки не скрываются)."""
    try:
        data = fetch_cbr_rate()
    except PricingError as e:
        logger.warning("не удалось обновить курс ЦБ: [%s] %s", e.kind, e)
        _mark_stale(CBR_KEY, str(e))
        return {"ok": False, "error": f"{e.kind}: {e}", "snapshot": get_cbr_rate()}
    except Exception as e:  # noqa: BLE001
        logger.exception("непредвиденная ошибка обновления курса ЦБ")
        _mark_stale(CBR_KEY, str(e))
        return {"ok": False, "error": f"unexpected: {e}", "snapshot": get_cbr_rate()}
    try:
        _save(CBR_KEY, data)
    except Exception as e:  # noqa: BLE001
        logger.exception("не удалось сохранить курс ЦБ")
        return {"ok": False, "error": f"save: {e}", "snapshot": get_cbr_rate()}
    logger.info("курс ЦБ обновлён: %s ₽ за %s USD", data.get("vunit_rate"), data.get("nominal", 1))
    return {"ok": True, "error": "", "snapshot": data}


# --------------------------------------------------------------------------- #
# Пик/непик                                                                   #
# --------------------------------------------------------------------------- #


def is_peak(at: datetime, pricing: dict) -> bool:
    """Пиковый ли тариф для момента `at` (UTC)."""
    if at.tzinfo is None:
        at = at.replace(tzinfo=timezone.utc)
    else:
        at = at.astimezone(timezone.utc)
    # Выходные — непик.
    if at.weekday() not in pricing.get("peak_weekdays", PEAK_WEEKDAYS):
        return False
    # Китайские гос. праздники — непик (опубликованное исключение).
    if at.strftime("%Y-%m-%d") in pricing.get("holidays", []):
        return False
    hour = at.hour
    for start, end in pricing.get("peak_hours", PEAK_HOURS):
        if start <= hour < end:
            return True
    return False


def resolve_rates(pricing: dict, model: str, peak: bool) -> dict | None:
    """Ставки (вход-мисс, вход-хит, выход) за 1 млн токенов для модели/режима."""
    models = pricing.get("models", {})
    m = models.get(model)
    if not m:
        return None
    key = "peak" if peak else "off_peak"
    try:
        return {
            "input_miss": float(m["cache_miss"][key]),
            "input_hit": float(m["cache_hit"][key]),
            "output": float(m["output"][key]),
        }
    except (KeyError, TypeError, ValueError):
        return None
