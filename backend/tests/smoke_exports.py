"""Проверка генераторов файлов (этап 3A.3) — без сети.

Запуск (нужны openpyxl/python-docx/python-pptx; есть в бандле DSH):
    python -m tests.smoke_exports   (из backend/, python с библиотеками)
"""
import io
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))

from tools import exports  # noqa: E402

tmp = Path(__file__).resolve().parents[1] / "data" / "_smoke_exports"
if tmp.exists():
    shutil.rmtree(tmp, ignore_errors=True)
tmp.mkdir(parents=True, exist_ok=True)

try:
    # --- DOCX: русский текст + таблица ---
    name, data = exports.generate({
        "format": "docx", "filename": "отчёт", "title": "Отчёт",
        "sections": [{
            "heading": "Раздел 1", "paragraphs": ["Привет, мир"],
            "table": {"headers": ["A", "B"], "rows": [["1", "2"], ["3", "4"]]},
        }],
    })
    assert name.endswith(".docx")
    from docx import Document

    d = Document(io.BytesIO(data))
    text = "\n".join(p.text for p in d.paragraphs)
    assert "Отчёт" in text and "Привет, мир" in text and "Раздел 1" in text
    assert len(d.tables) == 1 and d.tables[0].rows[1].cells[0].text == "1"
    print("DOCX: OK (русский текст + таблица)")

    # --- XLSX: числа + формула ---
    name, data = exports.generate({
        "format": "xlsx", "filename": "calc",
        "table": {"headers": ["a", "b"], "rows": [[1, 2], ["=SUM(A2:B2)"]], },
    })
    from openpyxl import load_workbook

    wb = load_workbook(io.BytesIO(data))
    ws = wb.active
    assert ws["A2"].value == 1 and ws["B2"].value == 2, "числа должны быть числами"
    assert ws["A3"].value == "=SUM(A2:B2)", "формула должна сохраняться"
    print("XLSX: OK (числа + формула)")

    # --- CSV ---
    name, data = exports.generate({
        "format": "csv", "filename": "t",
        "table": {"headers": ["name", "age"], "rows": [["Алиса", 30], ["Боб", 25]]},
    })
    text = data.decode("utf-8-sig")
    assert "name" in text and "Алиса" in text and "30" in text
    print("CSV: OK")

    # --- TXT / MD / JSON / HTML / ZIP ---
    name, data = exports.generate({"format": "txt", "filename": "n", "title": "Т", "paragraphs": ["привет"]})
    assert "привет" in data.decode("utf-8")
    print("TXT: OK")

    name, data = exports.generate({"format": "md", "filename": "m", "title": "Т", "sections": [{"heading": "H", "paragraphs": ["p"]}]})
    assert "# Т" in data.decode("utf-8") and "## H" in data.decode("utf-8")
    print("MD: OK")

    name, data = exports.generate({"format": "json", "filename": "j", "data": {"a": 1}})
    import json

    assert json.loads(data) == {"a": 1}
    print("JSON: OK")

    name, data = exports.generate({"format": "html", "filename": "h", "title": "Док", "paragraphs": ["<b>тест</b>"]})
    html = data.decode("utf-8")
    assert "<!DOCTYPE html>" in html and "&lt;b&gt;тест&lt;/b&gt;" in html
    print("HTML: OK (экранирование)")

    name, data = exports.generate({"format": "zip", "filename": "z", "files": {"a.txt": "привет", "b.txt": "мир"}})
    import zipfile

    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        assert zf.read("a.txt").decode("utf-8") == "привет"
    print("ZIP: OK")

    # --- PPTX: несколько слайдов ---
    name, data = exports.generate({
        "format": "pptx", "filename": "pres", "title": "Заголовок",
        "slides": [{"title": "Слайд 1", "bullets": ["Пункт 1", "Пункт 2"]},
                   {"title": "Слайд 2", "bullets": ["Пункт 3"]}],
    })
    from pptx import Presentation

    prs = Presentation(io.BytesIO(data))
    assert len(prs.slides) == 3  # титульный + 2 контентных
    print("PPTX: OK (3 слайда)")

    # --- PDF: без fpdf2 должен честно сообщить об ошибке (или сгенерировать) ---
    try:
        name, data = exports.generate({"format": "pdf", "filename": "p", "title": "Т", "paragraphs": ["Привет"]})
        assert data[:4] == b"%PDF", "PDF должен начинаться с %PDF"
        print("PDF: OK (сгенерирован)")
    except exports.ExportError as e:
        assert "fpdf" in str(e).lower() or "библиотек" in str(e).lower()
        print("PDF: OK (корректная ошибка при отсутствии fpdf2):", str(e)[:60])

    print("SMOKE EXPORTS OK")
finally:
    shutil.rmtree(tmp, ignore_errors=True)
