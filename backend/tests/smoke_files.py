"""Проверка извлечения содержимого вложений (этап 3A.2) — без сети.

Запуск (нужны openpyxl/python-docx/python-pptx; есть в бандле DSH):
    python -m tests.smoke_files   (из backend/, python с библиотеками)
"""
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))

import file_processor  # noqa: E402

# Временный каталог внутри workspace (tempfile.mkdtemp создаёт каталоги с
# ограниченными ACL, которые песочница DSH блокирует).
tmp = Path(__file__).resolve().parents[1] / "data" / "_smoke_files"
if tmp.exists():
    shutil.rmtree(tmp, ignore_errors=True)
tmp.mkdir(parents=True, exist_ok=True)

try:
    # TXT
    (tmp / "note.txt").write_text("Hello world\nВторая строка", encoding="utf-8")
    r = file_processor.extract_text(tmp / "note.txt", "note.txt")
    assert r["supported"] and "Hello world" in r["text"], r
    print("TXT: OK")

    # JSON
    (tmp / "data.json").write_text('{"a": 1, "b": [1, 2]}', encoding="utf-8")
    r = file_processor.extract_text(tmp / "data.json", "data.json")
    assert r["supported"] and "1" in r["text"], r
    print("JSON: OK")

    # CSV (сохранение структуры строк/столбцов)
    (tmp / "table.csv").write_text("name,age\nAlice,30\nBob,25", encoding="utf-8")
    r = file_processor.extract_text(tmp / "table.csv", "table.csv")
    assert r["supported"] and "Alice" in r["text"] and "30" in r["text"], r
    print("CSV: OK")

    # XLSX (openpyxl) — листы и значения
    import openpyxl

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Sheet1"
    ws.append(["Name", "Value"])
    ws.append(["Alpha", 10])
    ws.append(["Beta", 20])
    wb.save(tmp / "book.xlsx")
    r = file_processor.extract_text(tmp / "book.xlsx", "book.xlsx")
    assert r["supported"] and "Alpha" in r["text"] and "Sheet1" in r["text"], r
    print("XLSX: OK")

    # DOCX (python-docx)
    import docx

    d = docx.Document()
    d.add_paragraph("Заголовок документа")
    d.add_paragraph("Текст параграфа")
    d.save(tmp / "doc.docx")
    r = file_processor.extract_text(tmp / "doc.docx", "doc.docx")
    assert r["supported"] and "Заголовок" in r["text"], r
    print("DOCX: OK")

    # PPTX (python-pptx)
    from pptx import Presentation

    prs = Presentation()
    slide = prs.slides.add_slide(prs.slide_layouts[1])
    slide.shapes.title.text = "Title slide"
    prs.save(tmp / "pres.pptx")
    r = file_processor.extract_text(tmp / "pres.pptx", "pres.pptx")
    assert r["supported"] and "Title slide" in r["text"], r
    print("PPTX: OK")

    # Неподдерживаемый формат (exe) — честный fallback
    (tmp / "script.exe").write_bytes(b"MZ\x00\x01fake")
    r = file_processor.extract_text(tmp / "script.exe", "script.exe")
    assert r["supported"] is False and "не поддерживается" in r["note"], r
    print("UNSUPPORTED (.exe): OK ->", r["note"])

    # Изображение — не поддерживается текстовой моделью
    (tmp / "img.png").write_bytes(b"\x89PNG\r\n\x1a\nfake")
    r = file_processor.extract_text(tmp / "img.png", "img.png")
    assert r["supported"] is False and "не поддерживается" in r["note"], r
    print("IMAGE (.png): OK ->", r["note"])

    print("SMOKE FILES OK")
finally:
    shutil.rmtree(tmp, ignore_errors=True)
