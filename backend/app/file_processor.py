"""Извлечение текстового содержимого из прикреплённых файлов.

Обработчики подключаются по фактическому расширению и загружаются лениво
(через importlib внутри функции): если библиотека не установлена — обработчик
честно сообщает «недоступен», а не молча пропускает данные.

Правила безопасности:
- читается ТОЛЬКО текст/значения (макросы, скрипты, формулы не исполняются);
- бинарные данные не передаются текстовой модели;
- для больших файлов используется поточное чтение (XLSX read_only), а
  результирующий текст обрезается с явным сообщением (без скрытого пропуска).
"""
from __future__ import annotations

import csv
import io
import json
from pathlib import Path

# Максимум извлекаемых символов на файл (явная обрезка с пометкой).
MAX_TEXT_CHARS = 120_000

_TEXT_EXTENSIONS = {".txt", ".md", ".json", ".log"}
_CSV_EXTENSIONS = {".csv", ".tsv"}
_XLSX_EXTENSIONS = {".xlsx", ".xlsm"}
_DOCX_EXTENSIONS = {".docx"}
_PDF_EXTENSIONS = {".pdf"}
_PPTX_EXTENSIONS = {".pptx"}
_IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp"}


def extract_text(path: Path, original_name: str) -> dict:
    """Извлечь текст из файла.

    Возвращает dict: {text, supported, handler, note}.
    supported=True — текст извлечён; note — пояснение/предупреждение.
    """
    ext = path.suffix.lower()
    try:
        if ext in _TEXT_EXTENSIONS:
            return _extract_text_file(path, original_name)
        if ext in _CSV_EXTENSIONS:
            return _extract_csv(path, original_name)
        if ext in _XLSX_EXTENSIONS:
            return _extract_xlsx(path, original_name)
        if ext in _DOCX_EXTENSIONS:
            return _extract_docx(path, original_name)
        if ext in _PDF_EXTENSIONS:
            return _extract_pdf(path, original_name)
        if ext in _PPTX_EXTENSIONS:
            return _extract_pptx(path, original_name)
        if ext in _IMAGE_EXTENSIONS:
            return {
                "text": "",
                "supported": False,
                "handler": "image",
                "note": "Изображение: файл прикреплён, но анализ этого формата пока "
                "не поддерживается (текстовая модель не принимает изображения, OCR не реализован).",
            }
        return {
            "text": "",
            "supported": False,
            "handler": ext,
            "note": "Файл прикреплён, но анализ этого формата пока не поддерживается.",
        }
    except Exception as e:  # noqa: BLE001 — не роняем отправку из-за одного файла
        return {
            "text": "",
            "supported": False,
            "handler": ext,
            "note": f"Не удалось прочитать файл: {e}",
        }


# --------------------------------------------------------------------------- #
# Обработчики                                                                 #
# --------------------------------------------------------------------------- #


def _decode_bytes(raw: bytes) -> str:
    for enc in ("utf-8", "utf-16", "cp1251", "latin-1"):
        try:
            return raw.decode(enc)
        except (UnicodeDecodeError, UnicodeError):
            continue
    return raw.decode("utf-8", "replace")


def _extract_text_file(path: Path, original_name: str) -> dict:
    text = _decode_bytes(path.read_bytes())
    if path.suffix.lower() == ".json":
        try:
            data = json.loads(text)
            text = json.dumps(data, ensure_ascii=False, indent=2)
        except Exception:
            pass  # оставляем как текст
    return _ok("text", text)


def _extract_csv(path: Path, original_name: str) -> dict:
    text = _decode_bytes(path.read_bytes())
    rows: list[str] = []
    try:
        delimiter = "\t" if path.suffix.lower() == ".tsv" else ","
        reader = csv.reader(io.StringIO(text), delimiter=delimiter)
        for row in reader:
            rows.append("\t".join(row))
    except Exception:
        rows = text.splitlines()
    return _ok("csv", "\n".join(rows))


def _extract_xlsx(path: Path, original_name: str) -> dict:
    try:
        import openpyxl  # noqa: PLC0415
    except ImportError:
        return _unavailable("xlsx", "openpyxl")
    wb = openpyxl.load_workbook(str(path), read_only=True, data_only=True)
    try:
        parts: list[str] = []
        for ws in wb.worksheets:
            parts.append(f"[Лист: {ws.title}]")
            lines: list[str] = []
            for row in ws.iter_rows(values_only=True):
                cells = ["" if c is None else str(c) for c in row]
                if any(cells):
                    lines.append("\t".join(cells))
            parts.append("\n".join(lines))
        return _ok("xlsx", "\n\n".join(parts))
    finally:
        wb.close()


def _extract_docx(path: Path, original_name: str) -> dict:
    try:
        import docx  # noqa: PLC0415
    except ImportError:
        return _unavailable("docx", "python-docx")
    d = docx.Document(str(path))
    parts = [p.text for p in d.paragraphs if p.text.strip()]
    for table in d.tables:
        parts.append("[Таблица]")
        for row in table.rows:
            parts.append("\t".join(cell.text for cell in row.cells))
    return _ok("docx", "\n".join(parts))


def _extract_pdf(path: Path, original_name: str) -> dict:
    try:
        from pypdf import PdfReader  # noqa: PLC0415
    except ImportError:
        try:
            from PyPDF2 import PdfReader  # noqa: PLC0415
        except ImportError:
            return _unavailable("pdf", "pypdf")
    reader = PdfReader(str(path))
    parts: list[str] = []
    for i, page in enumerate(reader.pages, 1):
        t = (page.extract_text() or "").strip()
        if t:
            parts.append(f"[Страница {i}]\n{t}")
    if not parts:
        return {
            "text": "",
            "supported": False,
            "handler": "pdf",
            "note": "В PDF нет текстового слоя (вероятно, скан). Файл прикреплён, "
            "но извлечение текста невозможно (OCR не реализован).",
        }
    return _ok("pdf", "\n\n".join(parts))


def _extract_pptx(path: Path, original_name: str) -> dict:
    try:
        from pptx import Presentation  # noqa: PLC0415
    except ImportError:
        return _unavailable("pptx", "python-pptx")
    prs = Presentation(str(path))
    parts: list[str] = []
    for i, slide in enumerate(prs.slides, 1):
        texts: list[str] = []
        for shape in slide.shapes:
            if shape.has_text_frame:
                t = shape.text_frame.text.strip()
                if t:
                    texts.append(t)
        if texts:
            parts.append(f"[Слайд {i}]\n" + "\n".join(texts))
    if not parts:
        return {
            "text": "",
            "supported": False,
            "handler": "pptx",
            "note": "В презентации не найдено текстовых надписей.",
        }
    return _ok("pptx", "\n\n".join(parts))


# --------------------------------------------------------------------------- #
# Вспомогательное                                                             #
# --------------------------------------------------------------------------- #


def _ok(handler: str, text: str) -> dict:
    truncated = False
    if len(text) > MAX_TEXT_CHARS:
        text = text[:MAX_TEXT_CHARS]
        truncated = True
    note = ""
    if truncated:
        note = f"Содержимое обрезано до {MAX_TEXT_CHARS} символов."
    return {"text": text, "supported": True, "handler": handler, "note": note}


def _unavailable(ext: str, lib: str) -> dict:
    return {
        "text": "",
        "supported": False,
        "handler": ext,
        "note": f"Файл прикреплён, но обработчик формата {ext} недоступен — "
        f"установите библиотеку {lib} (см. RUN_AGENTHUB.md).",
    }
