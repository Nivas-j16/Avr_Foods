"""
Invoice PDF rendering (A4) with ReportLab.

The spec names WeasyPrint. It needs the GTK/Pango runtime installed system-wide, so it
is not used here. This module is the only place that knows about the PDF library.
"""
import os
from collections import OrderedDict
from decimal import Decimal
from io import BytesIO
from xml.sax.saxutils import escape

from django.conf import settings as django_settings
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Image, KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

MAROON = colors.HexColor("#7A1F2B")
CREAM = colors.HexColor("#F7F0E1")
GRID = colors.HexColor("#D6CFC2")

_BUNDLED = os.path.join(django_settings.BASE_DIR, "assets", "fonts")
FONT_CANDIDATES = [
    # Bundled Poppins (brand font, SIL OFL, see assets/fonts/OFL-Poppins.txt); it includes the rupee sign.
    (os.path.join(_BUNDLED, "Poppins-Regular.ttf"), os.path.join(_BUNDLED, "Poppins-Bold.ttf")),
    # Bundled DejaVu Sans (free licence, see assets/fonts/LICENSE) as a fallback.
    (os.path.join(_BUNDLED, "DejaVuSans.ttf"), os.path.join(_BUNDLED, "DejaVuSans-Bold.ttf")),
    (r"C:\Windows\Fonts\arial.ttf", r"C:\Windows\Fonts\arialbd.ttf"),
    ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
]


def _register_fonts():
    """Use a Unicode font when available so the rupee sign prints. Falls back to Helvetica and 'Rs.'."""
    for regular, bold in FONT_CANDIDATES:
        if os.path.exists(regular) and os.path.exists(bold):
            pdfmetrics.registerFont(TTFont("AVRSans", regular))
            pdfmetrics.registerFont(TTFont("AVRSans-Bold", bold))
            return "AVRSans", "AVRSans-Bold", "\u20b9"
    return "Helvetica", "Helvetica-Bold", "Rs."


REG, BOLD, RUPEE = _register_fonts()


def fmt_money(value):
    """Indian digit grouping: 1,23,45,678.90"""
    d = Decimal(value).quantize(Decimal("0.01"))
    sign = "-" if d < 0 else ""
    whole, frac = f"{abs(d):.2f}".split(".")
    if len(whole) > 3:
        head, tail = whole[:-3], whole[-3:]
        groups = []
        while len(head) > 2:
            groups.insert(0, head[-2:])
            head = head[:-2]
        if head:
            groups.insert(0, head)
        whole = ",".join(groups) + "," + tail
    return f"{sign}{whole}.{frac}"


def _money(value):
    return fmt_money(value)


def _p(text, style):
    return Paragraph(escape(str(text or "")).replace("\n", "<br/>"), style)


def _styles():
    base = getSampleStyleSheet()
    s = {
        "body": ParagraphStyle("body", parent=base["Normal"], fontName=REG, fontSize=8.5, leading=11),
        "small": ParagraphStyle("small", parent=base["Normal"], fontName=REG, fontSize=7.5, leading=9.5, textColor=colors.HexColor("#555555")),
        "bold": ParagraphStyle("bold", parent=base["Normal"], fontName=BOLD, fontSize=8.5, leading=11),
        "title": ParagraphStyle("title", parent=base["Normal"], fontName=BOLD, fontSize=15, leading=18, textColor=MAROON, alignment=2),
        "company": ParagraphStyle("company", parent=base["Normal"], fontName=BOLD, fontSize=14, leading=17, textColor=MAROON),
        "label": ParagraphStyle("label", parent=base["Normal"], fontName=BOLD, fontSize=7.5, leading=9, textColor=colors.HexColor("#666666")),
        "cell_r": ParagraphStyle("cell_r", parent=base["Normal"], fontName=REG, fontSize=8.5, leading=11, alignment=2),
        "head": ParagraphStyle("head", parent=base["Normal"], fontName=BOLD, fontSize=8, leading=10, textColor=colors.white),
        "head_r": ParagraphStyle("head_r", parent=base["Normal"], fontName=BOLD, fontSize=8, leading=10, textColor=colors.white, alignment=2),
    }
    return s


def _logo(company):
    if not company.logo:
        return None
    try:
        path = company.logo.path
    except (ValueError, NotImplementedError):
        return None
    if not os.path.exists(path):
        return None
    img = Image(path)
    ratio = img.imageWidth / float(img.imageHeight or 1)
    height = 22 * mm
    img.drawHeight = height
    img.drawWidth = height * ratio
    return img


def _watermark(text):
    def draw(canvas, doc):
        if not text:
            return
        canvas.saveState()
        canvas.setFillColor(colors.HexColor("#E8DCC4"))
        canvas.setFont(BOLD, 60)
        canvas.translate(A4[0] / 2, A4[1] / 2)
        canvas.rotate(35)
        canvas.drawCentredString(0, 0, text)
        canvas.restoreState()
    return draw


def render_invoice_pdf(invoice, company):
    """Return the invoice as PDF bytes."""
    s = _styles()
    width = A4[0] - 30 * mm
    items = list(invoice.items.all())
    intra = invoice.supply_type == "INTRA"

    watermark = {"DRAFT": "DRAFT", "CANCELLED": "CANCELLED"}.get(invoice.status, "")
    title = "TAX INVOICE" if invoice.status != "DRAFT" else "TAX INVOICE (DRAFT)"

    # Header: company on the left, invoice details on the right
    story = []
    company_block = [Paragraph(escape(company.legal_name), s["company"])]
    if company.address:
        company_block.append(_p(company.address, s["body"]))
    contact = " · ".join(x for x in [
        f"{company.state}{' - ' + company.pin_code if company.pin_code else ''}",
        f"Phone {company.phone}" if company.phone else "", company.email,
    ] if x)
    if contact:
        company_block.append(_p(contact, s["small"]))
    if company.gstin:
        company_block.append(Paragraph(f"<b>GSTIN:</b> {escape(company.gstin)}", s["body"]))
    logo = _logo(company)
    if logo is not None:
        left_table = Table([[logo, company_block]], colWidths=[26 * mm, width * 0.5 - 26 * mm])
        left_table.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0)]))
        left_cell = left_table
    else:
        left_cell = company_block

    meta_rows = [
        ["Invoice No.", invoice.invoice_number or "Not yet issued"],
        ["Invoice date", invoice.invoice_date.strftime("%d-%m-%Y")],
        ["Due date", invoice.due_date.strftime("%d-%m-%Y") if invoice.due_date else "—"],
        ["Place of supply", invoice.place_of_supply],
    ]
    meta = Table([[Paragraph(a, s["label"]), _p(b, s["bold"])] for a, b in meta_rows], colWidths=[28 * mm, width * 0.5 - 28 * mm])
    meta.setStyle(TableStyle([("LEFTPADDING", (0, 0), (-1, -1), 0), ("VALIGN", (0, 0), (-1, -1), "TOP")]))
    right_cell = [Paragraph(title, s["title"]), Spacer(1, 3 * mm), meta]

    header = Table([[left_cell, right_cell]], colWidths=[width * 0.5, width * 0.5])
    header.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LINEBELOW", (0, 0), (-1, 0), 1.2, MAROON), ("BOTTOMPADDING", (0, 0), (-1, -1), 6), ("LEFTPADDING", (0, 0), (-1, -1), 0)]))
    story += [header, Spacer(1, 4 * mm)]

    # Bill to / ship to
    billing = [Paragraph("BILL TO", s["label"]), Paragraph(f"<b>{escape(invoice.billing_name)}</b>", s["body"]),
               _p(invoice.billing_address, s["body"])]
    if invoice.customer_gstin:
        billing.append(Paragraph(f"<b>GSTIN:</b> {escape(invoice.customer_gstin)}", s["body"]))
    shipping = [Paragraph("SHIP TO", s["label"]), _p(invoice.delivery_address or invoice.billing_address, s["body"])]
    parties = Table([[billing, shipping]], colWidths=[width / 2, width / 2])
    parties.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0), ("BOX", (0, 0), (0, 0), 0, colors.white)]))
    story += [parties, Spacer(1, 5 * mm)]

    # Item table
    head = ["#", "Description", "Qty", "Rate", "Disc %", "Taxable", "GST %"]
    if intra:
        head += ["CGST", "SGST"]
    else:
        head += ["IGST"]
    head += ["Amount"]
    rows = [[Paragraph(h, s["head_r"] if i >= 2 else s["head"]) for i, h in enumerate(head)]]
    for n, it in enumerate(items, 1):
        desc = [Paragraph(f"<b>{escape(it.product_name)}</b>", s["body"]),
                Paragraph(f"SKU {escape(it.product_sku)}" + (f" · HSN {escape(it.hsn_code)}" if it.hsn_code else ""), s["small"])]
        row = [str(n), desc, f"{it.quantity.normalize():f} {it.unit}", _money(it.unit_price),
               f"{it.discount_percent:.2f}", _money(it.taxable_amount), f"{it.gst_percent:.2f}"]
        row += [_money(it.cgst_amount), _money(it.sgst_amount)] if intra else [_money(it.igst_amount)]
        row += [_money(it.line_total)]
        rows.append([c if not isinstance(c, str) else Paragraph(escape(c), s["cell_r"] if i >= 2 else s["body"]) for i, c in enumerate(row)])

    widths = [8 * mm, 48 * mm, 19 * mm, 17 * mm, 12 * mm, 20 * mm, 11 * mm]
    widths += [15 * mm, 15 * mm] if intra else [16 * mm]
    widths += [0]  # amount takes the rest
    widths[-1] = width - sum(widths[:-1])
    table = Table(rows, colWidths=widths, repeatRows=1)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), MAROON),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LINEBELOW", (0, 1), (-1, -1), 0.4, GRID),
        ("ALIGN", (2, 1), (-1, -1), "RIGHT"),
        ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 3), ("RIGHTPADDING", (0, 0), (-1, -1), 3),
    ]))
    story += [table, Spacer(1, 4 * mm)]

    # GST breakdown by rate
    by_rate = OrderedDict()
    for it in items:
        g = by_rate.setdefault(it.gst_percent, {"taxable": Decimal("0"), "cgst": Decimal("0"), "sgst": Decimal("0"), "igst": Decimal("0")})
        g["taxable"] += it.taxable_amount
        g["cgst"] += it.cgst_amount
        g["sgst"] += it.sgst_amount
        g["igst"] += it.igst_amount
    summary_head = ["GST rate", "Taxable value"] + (["CGST", "SGST"] if intra else ["IGST"]) + ["Total tax"]
    srows = [[Paragraph(h, s["head"] if i == 0 else s["head_r"]) for i, h in enumerate(summary_head)]]
    for rate, g in by_rate.items():
        tax = g["cgst"] + g["sgst"] + g["igst"]
        vals = [f"{rate:.2f}%", _money(g["taxable"])] + ([_money(g["cgst"]), _money(g["sgst"])] if intra else [_money(g["igst"])]) + [_money(tax)]
        srows.append([Paragraph(escape(v), s["body"] if i == 0 else s["cell_r"]) for i, v in enumerate(vals)])
    sw = width * 0.55
    summary = Table(srows, colWidths=[sw / len(summary_head)] * len(summary_head))
    summary.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), MAROON), ("LINEBELOW", (0, 1), (-1, -1), 0.4, GRID),
        ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))

    # Totals on the right
    totals_rows = [
        ["Subtotal", _money(invoice.subtotal)],
        ["Discount", f"- {_money(invoice.discount_total)}"],
        ["Taxable value", _money(invoice.taxable_total)],
    ]
    if intra:
        totals_rows += [["CGST", _money(invoice.cgst_total)], ["SGST", _money(invoice.sgst_total)]]
    else:
        totals_rows += [["IGST", _money(invoice.igst_total)]]
    totals_rows += [["Round off", _money(invoice.round_off)]]
    tot = Table([[Paragraph(a, s["body"]), Paragraph(b, s["cell_r"])] for a, b in totals_rows], colWidths=[30 * mm, 36 * mm])
    tot.setStyle(TableStyle([("TOPPADDING", (0, 0), (-1, -1), 1.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 1.5), ("LINEBELOW", (0, -1), (-1, -1), 0.6, MAROON)]))
    grand = Table([[Paragraph("<b>Grand total</b>", s["bold"]), Paragraph(f"<b>{RUPEE} {_money(invoice.grand_total)}</b>", s["cell_r"])]],
                  colWidths=[30 * mm, 36 * mm])
    grand.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), CREAM), ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]))
    totals = Table([[summary, [tot, grand]]], colWidths=[width * 0.55, width * 0.45])
    totals.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0)]))
    story += [KeepTogether([totals, Spacer(1, 4 * mm), Paragraph(f"<b>Amount in words:</b> {escape(invoice.amount_in_words)}", s["body"])])]

    # Bank, terms and signature
    bank_lines = [b for b in [
        f"Bank: {company.bank_name}" if company.bank_name else "",
        f"A/c No: {company.bank_account_number}" if company.bank_account_number else "",
        f"IFSC: {company.bank_ifsc}" if company.bank_ifsc else "",
        f"Branch: {company.bank_branch}" if company.bank_branch else "",
    ] if b]
    terms_text = invoice.terms or company.invoice_terms
    left_info = [Paragraph("<b>Bank details</b>", s["body"])] + [_p(b, s["body"]) for b in bank_lines] if bank_lines else []
    left_info += [Spacer(1, 3 * mm), Paragraph("<b>Terms and conditions</b>", s["body"]), _p(terms_text, s["small"])]
    sign = [Paragraph(f"For <b>{escape(company.legal_name)}</b>", s["body"]), Spacer(1, 16 * mm),
            Paragraph("Authorized signatory", s["body"])]
    if company.signatory_name:
        sign.append(_p(company.signatory_name + (f", {company.signatory_designation}" if company.signatory_designation else ""), s["small"]))
    bottom = Table([[left_info, sign]], colWidths=[width * 0.6, width * 0.4])
    bottom.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0)]))
    story += [Spacer(1, 6 * mm), KeepTogether([bottom])]
    if company.invoice_footer:
        story += [Spacer(1, 3 * mm), Paragraph(escape(company.invoice_footer), s["small"])]

    def page_decor(canvas, doc):
        _watermark(watermark)(canvas, doc)
        canvas.saveState()
        canvas.setFont(REG, 7.5)
        canvas.setFillColor(colors.HexColor("#777777"))
        canvas.drawRightString(A4[0] - 15 * mm, 9 * mm, f"Page {doc.page}")
        canvas.drawString(15 * mm, 9 * mm, f"{invoice.invoice_number or 'Draft invoice'} · {company.legal_name}")
        canvas.restoreState()

    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm,
                            topMargin=14 * mm, bottomMargin=16 * mm,
                            title=invoice.invoice_number or "Draft invoice", author=company.legal_name)
    doc.build(story, onFirstPage=page_decor, onLaterPages=page_decor)
    return buffer.getvalue()
