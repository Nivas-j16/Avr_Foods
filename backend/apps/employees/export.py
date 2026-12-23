"""Monthly attendance sheet as Excel or PDF."""
from datetime import date, datetime
from io import BytesIO
from xml.sax.saxutils import escape

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from apps.billing.pdf import BOLD, REG

SUMMARY = [("present", "P"), ("absent", "A"), ("half_day", "H"), ("leave", "L"), ("holiday", "HO"), ("week_off", "WO"),
           ("worked_days", "Worked")]
FILLS = {"P": "D9F2E1", "A": "F8D7DA", "H": "FFF1C2", "L": "DCE8F8", "HO": "ECE7DC", "WO": "ECE7DC"}
LEGEND = "P Present · A Absent · H Half day · L Leave · HO Holiday · WO Week off · Worked = P + ½ H"


def _weekday_letters(sheet):
    return [date(sheet["year"], sheet["month"], d).strftime("%a")[0] for d in range(1, sheet["days_in_month"] + 1)]


def to_xlsx(sheet):
    wb = Workbook()
    ws = wb.active
    ws.title = f"{sheet['month_name'][:3]} {sheet['year']}"
    days = sheet["days_in_month"]
    ws["A1"] = f"AVR Foods · Attendance {sheet['month_name']} {sheet['year']}"
    ws["A1"].font = Font(bold=True, size=14, color="7A1F2B")
    ws["A2"] = LEGEND + (" · LOCKED" if sheet["locked"] else "")
    ws["A2"].font = Font(italic=True, color="666666")

    header = ["Code", "Name", "Department"] + [str(d) for d in range(1, days + 1)] + [label for _, label in SUMMARY]
    weekdays = ["", "", ""] + _weekday_letters(sheet) + [""] * len(SUMMARY)
    maroon = PatternFill("solid", fgColor="7A1F2B")
    for col, (label, wd) in enumerate(zip(header, weekdays), 1):
        top = ws.cell(row=4, column=col, value=label)
        top.font = Font(bold=True, color="FFFFFF")
        top.fill = maroon
        top.alignment = Alignment(horizontal="center")
        ws.cell(row=5, column=col, value=wd).alignment = Alignment(horizontal="center")

    for r, emp in enumerate(sheet["employees"], 6):
        ws.cell(row=r, column=1, value=emp["code"])
        ws.cell(row=r, column=2, value=emp["name"] + ("" if emp["is_active"] else " (archived)"))
        ws.cell(row=r, column=3, value=emp["department"])
        for d in range(1, days + 1):
            code = emp["days"].get(str(d))
            cell = ws.cell(row=r, column=3 + d, value=code or "")
            cell.alignment = Alignment(horizontal="center")
            if code:
                cell.fill = PatternFill("solid", fgColor=FILLS[code])
        for i, (key, _) in enumerate(SUMMARY):
            value = emp["summary"][key]
            ws.cell(row=r, column=4 + days + i, value=float(value) if key == "worked_days" else value).font = Font(bold=True)

    ws.column_dimensions["A"].width = 11
    ws.column_dimensions["B"].width = 26
    ws.column_dimensions["C"].width = 16
    for d in range(1, days + 1):
        ws.column_dimensions[get_column_letter(3 + d)].width = 4.2
    for i in range(len(SUMMARY)):
        ws.column_dimensions[get_column_letter(4 + days + i)].width = 8
    ws.freeze_panes = "D6"
    buffer = BytesIO()
    wb.save(buffer)
    return buffer.getvalue()


def to_pdf(sheet):
    page = landscape(A4)
    usable = page[0] - 16 * mm
    days = sheet["days_in_month"]
    small = ParagraphStyle("s", fontName=REG, fontSize=6.5, leading=8)
    head = ParagraphStyle("h", fontName=BOLD, fontSize=6.5, leading=8, textColor=colors.white, alignment=1)

    name_w, dept_w, sum_w = 34 * mm, 18 * mm, 9 * mm
    day_w = (usable - name_w - dept_w - sum_w * len(SUMMARY)) / days
    widths = [name_w, dept_w] + [day_w] * days + [sum_w] * len(SUMMARY)

    header = [Paragraph("Employee", head), Paragraph("Dept.", head)]
    header += [Paragraph(f"{d}<br/>{w}", head) for d, w in zip(range(1, days + 1), _weekday_letters(sheet))]
    header += [Paragraph(label, head) for _, label in SUMMARY]
    data = [header]
    style = [
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#7A1F2B")),
        ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#D6CFC2")),
        ("FONTNAME", (0, 1), (-1, -1), REG), ("FONTSIZE", (0, 1), (-1, -1), 6.5),
        ("ALIGN", (2, 1), (-1, -1), "CENTER"), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 1.5), ("RIGHTPADDING", (0, 0), (-1, -1), 1.5),
        ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
    ]
    for r, emp in enumerate(sheet["employees"], 1):
        label = f"{escape(emp['name'])}<br/><font size=5.5 color='#777777'>{escape(emp['code'] or '')}</font>"
        row = [Paragraph(label, small), Paragraph(escape(emp["department"]), small)]
        for d in range(1, days + 1):
            code = emp["days"].get(str(d)) or ""
            row.append(code)
            if code:
                style.append(("BACKGROUND", (1 + d, r), (1 + d, r), colors.HexColor("#" + FILLS[code])))
        row += [str(emp["summary"][key]) for key, _ in SUMMARY]
        data.append(row)

    table = Table(data, colWidths=widths, repeatRows=1)
    table.setStyle(TableStyle(style))
    title = ParagraphStyle("t", fontName=BOLD, fontSize=13, leading=16, textColor=colors.HexColor("#7A1F2B"))
    meta = ParagraphStyle("m", fontName=REG, fontSize=7.5, leading=10, textColor=colors.HexColor("#555555"))

    def footer(canvas, doc):
        canvas.saveState()
        canvas.setFont(REG, 7)
        canvas.setFillColor(colors.HexColor("#777777"))
        canvas.drawString(8 * mm, 6 * mm, f"Generated {datetime.now():%d-%m-%Y %H:%M} · AVR Foods")
        canvas.drawRightString(page[0] - 8 * mm, 6 * mm, f"Page {doc.page}")
        canvas.restoreState()

    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=page, leftMargin=8 * mm, rightMargin=8 * mm, topMargin=10 * mm, bottomMargin=12 * mm,
                            title=f"Attendance {sheet['month_name']} {sheet['year']}", author="AVR Foods")
    story = [
        Paragraph(f"Attendance · {sheet['month_name']} {sheet['year']}" + (" (locked)" if sheet["locked"] else ""), title),
        Paragraph(LEGEND, meta), Spacer(1, 3 * mm), table,
    ]
    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    return buffer.getvalue()
