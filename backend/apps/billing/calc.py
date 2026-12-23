"""GST and invoice total calculations. Pure functions, no database access."""
from decimal import Decimal

from common.utils import money

HUNDRED = Decimal("100")
ZERO = Decimal("0")


def gst_split(taxable, gst_percent, intra_state):
    """
    Split GST for one line. Intra-state supply is CGST + SGST (half each; any odd paisa goes to SGST).
    Inter-state supply is IGST.
    """
    total = money(Decimal(taxable) * Decimal(gst_percent) / HUNDRED)
    if intra_state:
        cgst = money(total / 2)
        return {"cgst": cgst, "sgst": total - cgst, "igst": ZERO, "gst": total}
    return {"cgst": ZERO, "sgst": ZERO, "igst": total, "gst": total}


def line_amounts(quantity, unit_price, discount_percent, gst_percent, intra_state):
    gross = money(Decimal(quantity) * Decimal(unit_price))
    discount = money(gross * Decimal(discount_percent) / HUNDRED)
    taxable = gross - discount
    split = gst_split(taxable, gst_percent, intra_state)
    return {
        "gross_amount": gross,
        "discount_amount": discount,
        "taxable_amount": taxable,
        "gst_percent": Decimal(gst_percent),
        "cgst_amount": split["cgst"],
        "sgst_amount": split["sgst"],
        "igst_amount": split["igst"],
        "line_total": taxable + split["gst"],
    }


def invoice_totals(lines):
    """Sum line amounts and round the grand total to the nearest rupee (round-off shown separately)."""
    def total(key):
        return sum((l[key] for l in lines), ZERO)

    taxable = total("taxable_amount")
    cgst, sgst, igst = total("cgst_amount"), total("sgst_amount"), total("igst_amount")
    gst = cgst + sgst + igst
    exact = taxable + gst
    rounded = Decimal(int(exact.to_integral_value(rounding="ROUND_HALF_UP")))
    round_off = money(rounded - exact)
    return {
        "subtotal": total("gross_amount"),
        "discount_total": total("discount_amount"),
        "taxable_total": taxable,
        "cgst_total": cgst,
        "sgst_total": sgst,
        "igst_total": igst,
        "gst_total": gst,
        "round_off": round_off,
        "grand_total": money(exact + round_off),
    }
