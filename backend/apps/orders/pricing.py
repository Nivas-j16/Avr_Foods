from decimal import Decimal

from apps.customers.models import CustomerPriceList
from common.utils import money

HUNDRED = Decimal("100")


def resolve_unit_price(customer, product):
    """Customer-specific price when configured, otherwise the product's standard selling price."""
    override = CustomerPriceList.objects.filter(customer=customer, product=product).values_list("price", flat=True).first()
    return Decimal(override) if override is not None else product.standard_selling_price


def price_lines(customer, items):
    """
    items: list of dicts with product (Product), quantity (Decimal), discount_percent (Decimal).
    Returns (lines, totals). Amounts are rounded per line, then summed.
    """
    lines = []
    for item in items:
        product = item["product"]
        quantity = Decimal(item["quantity"])
        discount_percent = Decimal(item.get("discount_percent") or 0)
        unit_price = resolve_unit_price(customer, product)
        gross = money(quantity * unit_price)
        discount = money(gross * discount_percent / HUNDRED)
        lines.append({
            "product": product,
            "unit": product.unit,
            "quantity": quantity,
            "unit_price": money(unit_price),
            "discount_percent": discount_percent,
            "gross_amount": gross,
            "discount_amount": discount,
            "taxable_amount": gross - discount,
        })
    totals = {
        "subtotal": sum((l["gross_amount"] for l in lines), Decimal("0")),
        "discount_total": sum((l["discount_amount"] for l in lines), Decimal("0")),
        "taxable_total": sum((l["taxable_amount"] for l in lines), Decimal("0")),
    }
    return lines, totals
