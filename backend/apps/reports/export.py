"""Turn report data into JSON-ready dicts, Excel workbooks and PDF files."""
from datetime import date, datetime
from decimal import Decimal
from io import BytesIO
from xml.sax.saxutils import escape

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from apps.billing.pdf import BOLD, REG, fmt_money

SUMMED_KINDS = ("money", "number")


def totals_for(columns, rows):
    totals = {}
    for c in columns:
        if c["kind"] in SUMMED_KINDS:
            totals[c["key"]] = sum((Decimal(str(r.get(c["key"]) or 0)) for r in rows), Decimal("0"))
    return totals


def _json_value(value):
    if value is None:
        return None
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, date):
        return value.isoformat()
    return value


def to_json(title, filters, columns, rows, totals):
    return {
        "title": title,
        "filters": filters,
        "columns": columns,
        "rows": [{k: _json_value(v) for k, v in r.items()} for r in rows],
        "totals": {k: _json_value(v) for k, v in totals.items()},
    }


def _cell(value, kind):
    if value is None or value == "":
        return ""
    if kind == "money":
        return fmt_money(value)
    if kind == "percent":
        return f"{Decimal(value):.2f}%"
    if kind == "date":
        return value.strftime("%d-%m-%Y") if hasattr(value, "strftime") else str(value)
    if kind == "number":
        return f"{Decimal(value):,.3f}".rstrip("0").rstrip(".") if isinstance(value, Decimal) else str(value)
    return str(value)


def to_xlsx(title, filters, columns, rows, totals):
    wb = Workbook()
    ws = wb.active
    ws.title = title[:30]
    ws["A1"] = title
    ws["A1"].font = Font(bold=True, size=14, color="7A1F2B")
    ws["A2"] = filters
    ws["A2"].font = Font(italic=True, color="666666")
    header_fill = PatternFill("solid", fgColor="7A1F2B")
    for idx, c in enumerate(columns, 1):
        cell = ws.cell(row=4, column=idx, value=c["label"])
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = header_fill
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    for r_idx, row in enumerate(rows, 5):
        for c_idx, c in enumerate(columns, 1):
            value = row.get(c["key"])
            if isinstance(value, Decimal):
                value = float(value)
            cell = ws.cell(row=r_idx, column=c_idx, value=value)
            if c["kind"] == "money":
                cell.number_format = "#,##0.00"
            elif c["kind"] == "percent":
                cell.number_format = "0.00"
            elif c["kind"] == "date" and value is not None:
                cell.number_format = "DD-MM-YYYY"
    if totals:
        total_row = 5 + len(rows)
        ws.cell(row=total_row, column=1, value="Total").font = Font(bold=True)
        for c_idx, c in enumerate(columns, 1):
            if c["key"] in totals:
                cell = ws.cell(row=total_row, column=c_idx, value=float(totals[c["key"]]))
                cell.font = Font(bold=True)
                cell.number_format = "#,##0.00" if c["kind"] == "money" else "#,##0.###"
    for idx, c in enumerate(columns, 1):
        width = max(12, min(40, len(c["label"]) + 4))
        for row in rows[:200]:
            width = max(width, min(45, len(_cell(row.get(c["key"]), c["kind"])) + 2))
        ws.column_dimensions[ws.cell(row=4, column=idx).column_letter].width = width
    ws.freeze_panes = "A5"
    buffer = BytesIO()
    wb.save(buffer)
    return buffer.getvalue()


def to_pdf(title, filters, columns, rows, totals):
    landscape_page = len(columns) > 6
    page = landscape(A4) if landscape_page else A4
    usable = page[0] - 24 * mm
    styles = {
        "title": ParagraphStyle("t", fontName=BOLD, fontSize=13, leading=16, textColor=colors.HexColor("#7A1F2B")),
        "meta": ParagraphStyle("m", fontName=REG, fontSize=8, leading=10, textColor=colors.HexColor("#555555")),
        "head": ParagraphStyle("h", fontName=BOLD, fontSize=7.5, leading=9, textColor=colors.white),
        "cell": ParagraphStyle("c", fontName=REG, fontSize=7.5, leading=9),
        "cell_r": ParagraphStyle("cr", fontName=REG, fontSize=7.5, leading=9, alignment=2),
        "head_r": ParagraphStyle("hr", fontName=BOLD, fontSize=7.5, leading=9, textColor=colors.white, alignment=2),
    }

    # Give text columns more room than number columns.
    weights = [2.2 if c["kind"] == "text" else 1.0 for c in columns]
    widths = [usable * w / sum(weights) for w in weights]

    def numeric(c):
        return c["kind"] in ("money", "number", "percent")

    data = [[Paragraph(escape(c["label"]), styles["head_r" if numeric(c) else "head"]) for c in columns]]
    for r in rows:
        data.append([Paragraph(escape(_cell(r.get(c["key"]), c["kind"])), styles["cell_r" if numeric(c) else "cell"]) for c in columns])
    if totals:
        data.append([Paragraph("<b>Total</b>", styles["cell"])] + [
            Paragraph(f"<b>{escape(_cell(totals[c['key']], c['kind']))}</b>", styles["cell_r"]) if c["key"] in totals else ""
            for c in columns[1:]
        ])
    table = Table(data, colWidths=widths, repeatRows=1)
    style = [
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#7A1F2B")),
        ("LINEBELOW", (0, 1), (-1, -1), 0.3, colors.HexColor("#D6CFC2")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("LEFTPADDING", (0, 0), (-1, -1), 3), ("RIGHTPADDING", (0, 0), (-1, -1), 3),
    ]
    if totals:
        style.append(("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#F7F0E1")))
    table.setStyle(TableStyle(style))

    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=page, leftMargin=12 * mm, rightMargin=12 * mm, topMargin=12 * mm, bottomMargin=14 * mm,
                            title=title, author="AVR Foods")

    def footer(canvas, d):
        canvas.saveState()
        canvas.setFont(REG, 7.5)
        canvas.setFillColor(colors.HexColor("#777777"))
        canvas.drawRightString(page[0] - 12 * mm, 8 * mm, f"Page {d.page}")
        canvas.drawString(12 * mm, 8 * mm, f"Generated {datetime.now():%d-%m-%Y %H:%M} · AVR Foods")
        canvas.restoreState()

    story = [Paragraph(escape(title), styles["title"]), Paragraph(escape(filters), styles["meta"]), Spacer(1, 4 * mm), table]
    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    return buffer.getvalue()
