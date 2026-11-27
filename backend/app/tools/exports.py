"""Генерация файлов по структурированной спецификации (этап 3A.3).

ИИ-модель готовит содержимое (заголовки, абзацы, таблицы, слайды), а локальный
backend создаёт физический файл. Модель НЕ пишет файлы сама.

Поддерживаемые форматы: docx, xlsx, pdf, pptx, csv, txt, md, json, html, zip.

Единая спецификация документа (dict):
    {
        "format": "docx"|"xlsx"|"pdf"|"pptx"|"csv"|"txt"|"md"|"json"|"html"|"zip",
        "title": str,
        "filename": str (без расширения),
        "paragraphs": [str],
        "sections": [{"heading": str, "paragraphs": [str],
                      "table": {"headers": [str], "rows": [[...]]}}],
        "table": {"headers": [str], "rows": [[...]]},   # xlsx/csv (одна таблица)
        "slides": [{"title": str, "bullets": [str]}],    # pptx
        "data": any,                                      # json (произвольный)
        "files": {имя_файла: содержимое}                  # zip
    }

Библиотеки подключаются лениво: если библиотека не установлена — возбуждается
понятная ошибка, а не молчаливый пропуск.
"""
from __future__ import annotations

import csv
import io
import json
import re
from pathlib import Path

FORMATS = ("docx", "xlsx", "pdf", "pptx", "csv", "txt", "md", "json", "html", "zip")

EXTENSIONS = {
    "docx": ".docx",
    "xlsx": ".xlsx",
    "pdf": ".pdf",
    "pptx": ".pptx",
    "csv": ".csv",
    "txt": ".txt",
    "md": ".md",
    "json": ".json",
    "html": ".html",
    "zip": ".zip",
}


class ExportError(Exception):
    """Ошибка генерации файла (недоступная библиотека, неверная спецификация и т.п.)."""


def sanitize_filename(name: str) -> str:
    """Безопасное имя файла (без пути и опасных символов)."""
    name = (name or "").replace("\\", "/").split("/")[-1]
    name = re.sub(r"[^\w\s.\-]", "_", name, flags=re.UNICODE).strip()
    name = re.sub(r"\s+", "_", name)
    if not name:
        name = "document"
    # убираем возможное расширение (добавим корректное)
    if "." in name:
        name = name.rsplit(".", 1)[0]
    return name[:80]


def generate(spec: dict) -> tuple[str, bytes]:
    """Сгенерировать файл. Возвращает (имя_файла, байты)."""
    fmt = (spec.get("format") or "").strip().lower()
    if fmt not in FORMATS:
        raise ExportError(f"Неподдерживаемый формат: {fmt!r}")
    base = sanitize_filename(spec.get("filename") or spec.get("title") or "document")
    filename = base + EXTENSIONS[fmt]
    try:
        data = _DISPATCH[fmt](spec)
    except ExportError:
        raise
    except ImportError as e:
        raise ExportError(f"Недоступна библиотека для формата {fmt}: {e.name}") from e
    except Exception as e:  # noqa: BLE001
        raise ExportError(f"Ошибка генерации {fmt}: {e}") from e
    return filename, data


# --------------------------------------------------------------------------- #
# Вспомогательное                                                             #
# --------------------------------------------------------------------------- #


def _flatten_text(spec: dict) -> list[str]:
    """Заголовок + разделы + абзацы → список строк (для txt/md/pdf/html)."""
    lines: list[str] = []
    title = spec.get("title")
    if title:
        lines.append(str(title))
        lines.append("")
    for p in spec.get("paragraphs") or []:
        lines.append(str(p))
    for section in spec.get("sections") or []:
        heading = section.get("heading")
        if heading:
            lines.append("")
            lines.append(str(heading))
        for p in section.get("paragraphs") or []:
            lines.append(str(p))
        tbl = section.get("table")
        if tbl:
            lines.extend(_table_as_text(tbl))
    tbl = spec.get("table")
    if tbl:
        lines.extend(_table_as_text(tbl))
    return [ln for ln in lines if ln.strip()] or [""]


def _table_as_text(table: dict) -> list[str]:
    headers = table.get("headers") or []
    rows = table.get("rows") or []
    out: list[str] = []
    if headers:
        out.append("\t".join(str(h) for h in headers))
    for row in rows:
        out.append("\t".join("" if c is None else str(c) for c in row))
    return out


def _coerce_cell(v):
    """Числовые строки → число; формулы (=...) — как есть; прочее — строка."""
    if isinstance(v, (int, float)):
        return v
    if isinstance(v, str):
        s = v.strip()
        if s.startswith("="):  # формула Excel
            return s
        try:
            return int(s)
        except ValueError:
            try:
                return float(s)
            except ValueError:
                return v
    return v


def _md_table(table: dict) -> list[str]:
    headers = table.get("headers") or []
    rows = table.get("rows") or []
    out: list[str] = []
    if headers:
        out.append("| " + " | ".join(str(h) for h in headers) + " |")
        out.append("|" + "|".join(["---"] * len(headers)) + "|")
    for row in rows:
        out.append("| " + " | ".join("" if c is None else str(c) for c in row) + " |")
    return out


def _find_cyrillic_font() -> str:
    """Путь к TTF-шрифту с кириллицей (Windows Arial; Linux DejaVu/Liberation).

    На Linux (Railway) системные шрифты лежат в /usr/share/fonts; в образе
    устанавливается пакет fonts-dejavu-core (DejaVuSans содержит кириллицу).
    """
    candidates = [
        # Windows
        "C:/Windows/Fonts/arial.ttf",
        "C:/Windows/Fonts/calibri.ttf",
        "C:/Windows/Fonts/segoeui.ttf",
        "C:/Windows/Fonts/verdana.ttf",
        # Linux (Debian/Railway) — DejaVu и Liberation содержат кириллицу
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
        "/usr/share/fonts/truetype/freefont/FreeSans.ttf",
        "/usr/share/fonts/dejavu/DejaVuSans.ttf",
    ]
    for c in candidates:
        if Path(c).exists():
            return c
    raise ExportError("Не найден TTF-шрифт с кириллицей для PDF")


# --------------------------------------------------------------------------- #
# Генераторы                                                                  #
# --------------------------------------------------------------------------- #


def _gen_docx(spec: dict) -> bytes:
    from docx import Document  # noqa: PLC0415

    doc = Document()
    title = spec.get("title")
    if title:
        doc.add_heading(str(title), level=1)

    for p in spec.get("paragraphs") or []:
        doc.add_paragraph(str(p))

    for section in spec.get("sections") or []:
        heading = section.get("heading")
        if heading:
            doc.add_heading(str(heading), level=2)
        for p in section.get("paragraphs") or []:
            doc.add_paragraph(str(p))
        tbl = section.get("table")
        if tbl:
            _docx_add_table(doc, tbl)

    tbl = spec.get("table")
    if tbl:
        _docx_add_table(doc, tbl)

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def _docx_add_table(doc, table: dict) -> None:
    headers = table.get("headers") or []
    rows = table.get("rows") or []
    ncols = len(headers) or (len(rows[0]) if rows else 1)
    t = doc.add_table(rows=1, cols=max(1, ncols))
    t.style = "Table Grid"
    hdr = t.rows[0].cells
    for i in range(ncols):
        hdr[i].text = str(headers[i]) if i < len(headers) else ""
    for row in rows:
        cells = t.add_row().cells
        for i in range(ncols):
            cells[i].text = "" if i >= len(row) or row[i] is None else str(row[i])


def _gen_xlsx(spec: dict) -> bytes:
    from openpyxl import Workbook  # noqa: PLC0415

    wb = Workbook()
    ws = wb.active
    ws.title = "Данные"

    tbl = spec.get("table")
    if tbl:
        _xlsx_fill_sheet(ws, tbl)

    # Дополнительные таблицы в разделах → отдельные листы.
    extra = [s for s in spec.get("sections") or [] if s.get("table")]
    for i, section in enumerate(extra, 1):
        sheet = wb.create_sheet(title=(section.get("heading") or f"Лист{i}")[:31])
        _xlsx_fill_sheet(sheet, section.get("table"))

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _xlsx_fill_sheet(ws, table: dict) -> None:
    headers = table.get("headers") or []
    rows = table.get("rows") or []
    if headers:
        ws.append([str(h) for h in headers])
    for row in rows:
        ws.append([_coerce_cell(c) for c in row])


def _gen_csv(spec: dict) -> bytes:
    buf = io.StringIO()
    w = csv.writer(buf)
    tbl = spec.get("table")
    if tbl:
        if tbl.get("headers"):
            w.writerow([str(h) for h in tbl["headers"]])
        for row in tbl.get("rows") or []:
            w.writerow(["" if c is None else str(c) for c in row])
    else:
        for line in _flatten_text(spec):
            w.writerow([line])
    # BOM — чтобы Excel корректно открывал кириллицу.
    return buf.getvalue().encode("utf-8-sig")


def _gen_txt(spec: dict) -> bytes:
    return "\n".join(_flatten_text(spec)).encode("utf-8")


def _gen_md(spec: dict) -> bytes:
    lines: list[str] = []
    title = spec.get("title")
    if title:
        lines.append("# " + str(title))
        lines.append("")
    for p in spec.get("paragraphs") or []:
        lines.append(str(p))
        lines.append("")
    for section in spec.get("sections") or []:
        if section.get("heading"):
            lines.append("## " + str(section["heading"]))
        for p in section.get("paragraphs") or []:
            lines.append(str(p))
        if section.get("table"):
            lines.extend(_md_table(section["table"]))
        lines.append("")
    tbl = spec.get("table")
    if tbl:
        lines.extend(_md_table(tbl))
    return "\n".join(lines).encode("utf-8")


def _gen_json(spec: dict) -> bytes:
    data = spec.get("data") if "data" in spec else spec
    return json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8")


def _gen_html(spec: dict) -> bytes:
    title = spec.get("title") or "Документ"
    parts = [
        "<!DOCTYPE html>",
        "<html lang='ru'>",
        "<head><meta charset='utf-8'>",
        f"<title>{_escape_html(str(title))}</title>",
        "<style>body{font-family:Segoe UI,Arial,sans-serif;max-width:860px;margin:24px auto;padding:0 16px;color:#1a1a1a}"
        "h1{border-bottom:1px solid #ccc;padding-bottom:6px}h2{margin-top:24px}"
        "table{border-collapse:collapse;width:100%}td,th{border:1px solid #ccc;padding:6px 10px}th{background:#f2f2f2}</style>",
        "</head><body>",
    ]
    if title:
        parts.append(f"<h1>{_escape_html(str(title))}</h1>")
    for p in spec.get("paragraphs") or []:
        parts.append(f"<p>{_escape_html(str(p))}</p>")
    for section in spec.get("sections") or []:
        if section.get("heading"):
            parts.append(f"<h2>{_escape_html(str(section['heading']))}</h2>")
        for p in section.get("paragraphs") or []:
            parts.append(f"<p>{_escape_html(str(p))}</p>")
        if section.get("table"):
            parts.append(_html_table(section["table"]))
    tbl = spec.get("table")
    if tbl:
        parts.append(_html_table(tbl))
    parts.append("</body></html>")
    return "\n".join(parts).encode("utf-8")


def _html_table(table: dict) -> str:
    headers = table.get("headers") or []
    rows = table.get("rows") or []
    out = ["<table>"]
    if headers:
        out.append("<tr>" + "".join(f"<th>{_escape_html(str(h))}</th>" for h in headers) + "</tr>")
    for row in rows:
        out.append("<tr>" + "".join(
            f"<td>{_escape_html('' if c is None else str(c))}</td>" for c in row
        ) + "</tr>")
    out.append("</table>")
    return "".join(out)


def _escape_html(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _gen_pdf(spec: dict) -> bytes:
    from fpdf import FPDF  # noqa: PLC0415

    font = _find_cyrillic_font()
    pdf = FPDF()
    pdf.add_page()
    pdf.add_font("Cyr", "", font, uni=True)
    pdf.set_font("Cyr", size=14)

    title = spec.get("title")
    if title:
        pdf.multi_cell(0, 8, str(title))
        pdf.ln(3)

    pdf.set_font("Cyr", size=11)
    for line in _flatten_text(spec):
        if line == str(title):
            continue
        pdf.multi_cell(0, 6, line)
        pdf.ln(1)
    return bytes(pdf.output())


def _gen_pptx(spec: dict) -> bytes:
    from pptx import Presentation  # noqa: PLC0415

    prs = Presentation()
    title_layout = prs.slide_layouts[0]
    slide = prs.slides.add_slide(title_layout)
    slide.shapes.title.text = str(spec.get("title") or "Презентация")

    slides = spec.get("slides") or []
    if not slides:
        # Разделы → слайды (заголовок + абзацы).
        for section in spec.get("sections") or []:
            slides.append({
                "title": section.get("heading") or "",
                "bullets": section.get("paragraphs") or [],
            })

    content_layout = prs.slide_layouts[1]
    for s in slides:
        sl = prs.slides.add_slide(content_layout)
        sl.shapes.title.text = str(s.get("title") or "")
        body = sl.placeholders[1].text_frame
        bullets = s.get("bullets") or s.get("paragraphs") or []
        for i, b in enumerate(bullets):
            p = body.paragraphs[0] if i == 0 else body.add_paragraph()
            p.text = str(b)

    buf = io.BytesIO()
    prs.save(buf)
    return buf.getvalue()


def _gen_zip(spec: dict) -> bytes:
    import zipfile  # noqa: PLC0415

    buf = io.BytesIO()
    files = spec.get("files") or {}
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, content in files.items():
            zf.writestr(name, content if isinstance(content, (str, bytes)) else str(content))
        if not files:
            zf.writestr("content.txt", "\n".join(_flatten_text(spec)))
    return buf.getvalue()


_DISPATCH = {
    "docx": _gen_docx,
    "xlsx": _gen_xlsx,
    "pdf": _gen_pdf,
    "pptx": _gen_pptx,
    "csv": _gen_csv,
    "txt": _gen_txt,
    "md": _gen_md,
    "json": _gen_json,
    "html": _gen_html,
    "zip": _gen_zip,
}
