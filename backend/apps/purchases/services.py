from decimal import Decimal

from django.db import transaction
from rest_framework.exceptions import ValidationError

from apps.inventory import services as stock
from apps.inventory.models import StockMovement
from common.utils import money

from .models import GoodsReceipt, GoodsReceiptItem, PurchaseOrder, PurchaseOrderItem

HUNDRED = Decimal("100")


def build_lines(items):
    """
    items: dicts with material, quantity, optional rate, discount_percent.
    Rate defaults to the material's purchase rate. GST comes from the material.
    Returns (lines, totals).
    """
    lines = []
    for item in items:
        material = item["material"]
        quantity = Decimal(item["quantity"])
        rate = Decimal(item["rate"]) if item.get("rate") is not None else material.purchase_rate
        discount_percent = Decimal(item.get("discount_percent") or 0)
        gst_percent = material.gst_percent
        gross = money(quantity * rate)
        taxable = gross - money(gross * discount_percent / HUNDRED)
        gst = money(taxable * gst_percent / HUNDRED)
        lines.append({
            "material": material,
            "unit": material.unit,
            "quantity": quantity,
            "rate": money(rate),
            "discount_percent": discount_percent,
            "gst_percent": gst_percent,
            "taxable_amount": taxable,
            "gst_amount": gst,
            "line_total": taxable + gst,
        })
    totals = {
        "taxable_total": sum((l["taxable_amount"] for l in lines), Decimal("0")),
        "gst_total": sum((l["gst_amount"] for l in lines), Decimal("0")),
    }
    totals["grand_total"] = totals["taxable_total"] + totals["gst_total"]
    return lines, totals


@transaction.atomic
def receive_goods(purchase_order_id, user, received_date, notes, lines):
    """
    Record a (possibly partial) delivery against a purchase order.
    lines: list of {"po_item": PurchaseOrderItem id, "quantity": Decimal}.
    Locks the purchase order row so two receipts cannot both over-receive the same item.
    """
    po = PurchaseOrder.objects.select_for_update().get(pk=purchase_order_id)
    if po.status not in PurchaseOrder.OPEN:
        raise ValidationError("Goods can only be received against an ordered purchase.")

    items = {item.pk: item for item in PurchaseOrderItem.objects.filter(purchase_order=po).select_for_update()}
    for line in lines:
        item = items.get(line["po_item"])
        if item is None:
            raise ValidationError({"lines": "An item does not belong to this purchase order."})
        if line["quantity"] > item.pending_qty:
            raise ValidationError({
                "lines": f"{item.material.code}: only {item.pending_qty} {item.unit} is still pending."
            })

    receipt = GoodsReceipt.objects.create(
        purchase_order=po, received_date=received_date, notes=notes, received_by=user
    )
    warehouse = stock.default_warehouse()
    for line in lines:
        item = items[line["po_item"]]
        GoodsReceiptItem.objects.create(receipt=receipt, po_item=item, quantity=line["quantity"])
        item.received_qty += line["quantity"]
        item.save(update_fields=["received_qty"])
        # Received goods go into raw material stock.
        stock.move_raw(
            item.material, warehouse, line["quantity"], StockMovement.Type.PURCHASE_INWARD,
            user=user, reference=receipt.grn_number, notes=f"Goods received against {po.po_number}",
        )

    fully = all(item.received_qty >= item.quantity for item in items.values())
    po.status = PurchaseOrder.Status.RECEIVED if fully else PurchaseOrder.Status.PARTIALLY_RECEIVED
    po.save(update_fields=["status", "updated_at"])
    return receipt
