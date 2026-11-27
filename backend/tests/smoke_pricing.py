"""Проверка парсинга тарифов/курса и расчёта стоимости (этап 3A.1) — без сети.

Запуск из backend/:  .venv\\Scripts\\python.exe -m tests.smoke_pricing
"""
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path

import app.db as db

_smoke = Path(__file__).resolve().parents[1] / "data" / "_smoke_pricing"
_smoke.mkdir(parents=True, exist_ok=True)
db.DATA_DIR = _smoke
db.DB_PATH = _smoke / "agenthub.db"

from app import pricing, repo, usage  # noqa: E402

# Фикстура таблицы тарифов (структура страницы api-docs.deepseek.com/quick_start/pricing).
PRICING_HTML = """
<html><body>
<table>
  <tr><th>MODEL</th><th>deepseek-flash(1)</th><th>deepseek-v4-pro</th></tr>
  <tr><td>PRICING(2)</td><td>1M INPUT TOKENS (CACHE HIT)</td><td>OFF-PEAK</td><td>$0.003</td><td>$0.022</td></tr>
  <tr><td>PEAK</td><td>$0.006</td><td>$0.044</td></tr>
  <tr><td>1M INPUT TOKENS (CACHE MISS)</td><td>OFF-PEAK</td><td>$0.15</td><td>$0.66</td></tr>
  <tr><td>PEAK</td><td>$0.3</td><td>$1.32</td></tr>
  <tr><td>1M OUTPUT TOKENS</td><td>OFF-PEAK</td><td>$0.6</td><td>$1.98</td></tr>
  <tr><td>PEAK</td><td>$1.2</td><td>$3.96</td></tr>
</table>
</body></html>
"""

CBR_XML = """<?xml version="1.0" encoding="windows-1251"?>
<ValCurs Date="18.11.2026" name="Foreign Currency Market">
  <Valute ID="R01235"><NumCode>840</NumCode><CharCode>USD</CharCode><Nominal>1</Nominal>
    <Name>Доллар США</Name><Value>82,4529</Value><VunitRate>82,4529</VunitRate></Valute>
</ValCurs>
"""

try:
    db.migrate()

    # 1) Парсинг тарифов.
    snapshot = pricing.parse_deepseek_pricing(PRICING_HTML)
    assert snapshot["currency"] == "USD"
    flash = snapshot["models"]["deepseek-flash"]
    v4 = snapshot["models"]["deepseek-v4-pro"]
    assert flash["cache_miss"]["peak"] == 0.3
    assert flash["cache_miss"]["off_peak"] == 0.15
    assert flash["cache_hit"]["peak"] == 0.006
    assert flash["output"]["peak"] == 1.2
    assert v4["cache_miss"]["peak"] == 1.32
    assert v4["output"]["peak"] == 3.96
    print("parse_deepseek_pricing: OK")

    # 2) Парсинг курса ЦБ.
    rate = pricing.parse_cbr_rate(CBR_XML)
    assert rate["char_code"] == "USD"
    assert rate["nominal"] == 1
    assert rate["vunit_rate"] == 82.4529
    assert rate["date"] == "18.11.2026"
    print("parse_cbr_rate: OK")

    # 3) Пик/непик.
    snap_with_meta = dict(snapshot)
    peak_2am = pricing.is_peak(datetime(2026, 11, 18, 2, 0, tzinfo=timezone.utc), snap_with_meta)  # среда 02:00 UTC
    off_noon = pricing.is_peak(datetime(2026, 11, 18, 12, 0, tzinfo=timezone.utc), snap_with_meta)  # среда 12:00
    off_sat = pricing.is_peak(datetime(2026, 11, 21, 2, 0, tzinfo=timezone.utc), snap_with_meta)  # суббота 02:00
    assert peak_2am is True
    assert off_noon is False
    assert off_sat is False
    print("is_peak: OK")

    # 4) Расчёт стоимости end-to-end (пик, v4-pro).
    snap_with_meta["source"] = "https://api-docs.deepseek.com/quick_start/pricing/"
    snap_with_meta["fetched_at"] = "2026-11-18T00:00:00+00:00"
    snap_with_meta["stale"] = False
    repo.put_setting("deepseek_pricing", json.dumps(snap_with_meta, ensure_ascii=False))
    cbr = {"source": "https://www.cbr.ru/scripts/XML_daily.asp", "fetched_at": "2026-11-18T00:00:00+00:00",
           "char_code": "USD", "nominal": 1, "value": 82.4529, "vunit_rate": 82.4529, "date": "18.11.2026"}
    repo.put_setting("cbr_rate", json.dumps(cbr, ensure_ascii=False))

    at = datetime(2026, 11, 18, 2, 0, tzinfo=timezone.utc)  # пик
    # v4-pro: 1M вход (miss) + 1M выход + 0 кэш → 1.32 + 3.96 = 5.28 USD.
    r = usage.compute_cost("deepseek-v4-pro", 1_000_000, 1_000_000, 0, at=at)
    assert r["calculated"] is True
    assert r["peak"] is True
    assert abs(r["cost"] - 5.28) < 1e-9, r["cost"]
    assert abs(r["cost_rub"] - 5.28 * 82.4529) < 1e-6, r["cost_rub"]
    assert r["currency"] == "USD"
    print("compute_cost (peak v4-pro): OK ->", round(r["cost"], 4), "USD /", round(r["cost_rub"], 2), "RUB")

    # 5) Кэш-хит учитывается по отдельному тарифу (off-peak, flash).
    at_off = datetime(2026, 11, 18, 12, 0, tzinfo=timezone.utc)  # непик
    # flash: 1M вход (miss) + 1M вход (hit) + 0 выход, непик = 0.15 + 0.003 = 0.153.
    r2 = usage.compute_cost("deepseek-flash", 2_000_000, 0, 1_000_000, at=at_off)
    assert r2["peak"] is False
    assert abs(r2["cost"] - 0.153) < 1e-9, r2["cost"]
    print("compute_cost (off-peak flash, cache hit): OK ->", r2["cost"])

    # 6) Без тарифа — «не рассчитано».
    r3 = usage.compute_cost("unknown-model", 100, 100, 0, at=at)
    assert r3["calculated"] is False
    print("compute_cost (без тарифа): OK -> not calculated")

    print("SMOKE PRICING OK")
finally:
    shutil.rmtree(_smoke, ignore_errors=True)
