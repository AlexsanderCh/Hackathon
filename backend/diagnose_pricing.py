"""Диагностика загрузки тарифов DeepSeek (этап 3A.1).

Выполняет ТОЛЬКО GET-запрос к официальной странице тарифов и пишет краткий
отчёт в корень проекта (diagnose_pricing_report.txt). Не требует прав
администратора и не обращается к платному API.

Запуск (из backend/):
    py -3.14 diagnose_pricing.py
    # или
    .venv\\Scripts\\python.exe diagnose_pricing.py
"""
from __future__ import annotations

import json
import re
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

PRICING_URL = "https://api-docs.deepseek.com/quick_start/pricing/"
TIMEOUT_S = 30.0

REPORT_PATH = Path(__file__).resolve().parent.parent / "diagnose_pricing_report.txt"


def _http_get(url: str):
    req = urllib.request.Request(url, headers={"User-Agent": "AgentHub-diagnose/0.1"})
    return urllib.request.urlopen(req, timeout=TIMEOUT_S)


def main() -> int:
    lines: list[str] = []
    now = datetime.now(timezone.utc).isoformat()
    lines.append(f"Диагностика тарифов DeepSeek — {now}")
    lines.append(f"URL: {PRICING_URL}")
    lines.append("")

    raw = None
    try:
        resp = _http_get(PRICING_URL)
        raw = resp.read()
        lines.append(f"HTTP статус: {resp.status} {getattr(resp, 'reason', '')}")
        lines.append(f"Content-Type: {resp.headers.get('Content-Type', '?')}")
        lines.append(f"Content-Length: {len(raw)} байт")
    except urllib.error.HTTPError as e:
        lines.append(f"HTTP ошибка: {e.code} {e.reason}")
        lines.append(f"Тело: {(e.read() or b'')[:500]!r}")
    except urllib.error.URLError as e:
        lines.append(f"Сетевая ошибка: {e.reason}")
        lines.append("=> Проверьте доступ к интернету и DNS.")
    except Exception as e:  # noqa: BLE001
        lines.append(f"Ошибка: {type(e).__name__}: {e}")

    if raw is not None:
        text = raw.decode("utf-8", "replace")
        lines.append("")
        lines.append("Присутствие маркеров в ИСХОДНОМ HTML:")
        for kw in ("deepseek-flash", "deepseek-v4-pro", "PRICING", "CACHE HIT",
                   "CACHE MISS", "OUTPUT TOKENS", "OFF-PEAK", "PEAK", "<table"):
            lines.append(f"  {kw!r:24} -> {text.count(kw)}")
        prices = re.findall(r"\$\d+(?:\.\d+)?", text)
        lines.append(f"  ценовых значений '$X': {len(prices)} -> {prices[:20]}")
        lines.append("")
        if any(k in text for k in ("deepseek-flash", "deepseek-v4-pro")) and prices:
            lines.append("ВЫВОД: цены присутствуют в исходном HTML (не формируются JS).")
        elif "deepseek-flash" in text and not prices:
            lines.append("ВЫВОД: модели есть, но цены в HTML отсутствуют — возможно, рендерятся JS.")
        else:
            lines.append("ВЫВОД: таблица/модели не найдены в исходном HTML.")

        # Пробуем штатный парсер и фиксируем точную причину ошибки.
        lines.append("")
        lines.append("Штатный парсер (app.pricing.parse_deepseek_pricing):")
        try:
            from app import pricing

            snap = pricing.parse_deepseek_pricing(text)
            lines.append("  OK. Модели:")
            lines.append(json.dumps(snap.get("models", {}), ensure_ascii=False, indent=2))
        except Exception as e:  # noqa: BLE001
            lines.append(f"  ОШИБКА: {type(e).__name__}: {e}")

    report = "\n".join(lines)
    REPORT_PATH.write_text(report, encoding="utf-8")
    print(report)
    print(f"\nОтчёт сохранён: {REPORT_PATH}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
