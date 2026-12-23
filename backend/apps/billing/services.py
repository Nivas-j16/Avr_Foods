"""
Invoice workflow.

  create (DRAFT) -> edit lines while draft -> finalize (number assigned, immutable)
    -> cancel (kept in history with a reason; order quantities released)

Draft invoices can be deleted. Finalized invoices are never edited or deleted.
"""
from datetime import timedelta
from decimal import Decimal

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.customers.models import Customer, CustomerAddress
from apps.orders.models import SalesOrder, SalesOrderItem
from apps.orders.pricing import price_lines

from .calc import invoice_totals, line_amounts
from .models import CompanySettings, Invoice, InvoiceItem
from .words import amount_in_words

ZERO = Decimal("0")


def _same_state(a, b):
    return (a or "").strip().lower() == (b or "").strip().lower()


def _address_text(address, customer):
    if address is None:
        return customer.billing_address
    return f"{address.label}: {address.address}, {address.state} - {address.pin_code}"


def _default_address(customer):
    return customer.addresses.filter(is_default_delivery=True).first() or customer.addresses.first()


def _order_remaining(order_item):
    """Dispatched but not yet on a finalized invoice, ignoring lines of the invoice being edited."""
    return order_item.qty_dispatched - order_item.qty_invoiced


@transaction.atomic
def _apply_lines(invoice, lines, company):
    """Replace the invoice's lines and recompute every total. lines: product, quantity, discount_percent, sales_order_item."""
    customer = invoice.customer
    intra = _same_state(company.state, customer.state)
    invoice.supply_type = "INTRA" if intra else "INTER"
    invoice.place_of_supply = customer.state

    if not lines:
        raise ValidationError({"lines": "Add at least one product to the invoice."})

    priced = []
    if invoice.sales_order_id is not None:
        seen = set()
        for line in lines:
            oi = line.get("sales_order_item")
            if oi is None:
                oi = invoice.sales_order.items.filter(product=line["product"]).first()
                if oi is None:
                    raise ValidationError({"lines": f"{line['product'].sku} is not on the order."})
            if oi.order_id != invoice.sales_order_id or oi.product_id != line["product"].pk:
                raise ValidationError({"lines": "An invoice line does not match the order."})
            if oi.pk in seen:
                raise ValidationError({"lines": f"{oi.product.sku} appears twice on the invoice."})
            seen.add(oi.pk)
            qty = Decimal(line["quantity"])
            remaining = _order_remaining(oi)
            if qty <= 0 or qty > remaining:
                raise ValidationError({"lines": f"{oi.product.sku}: only {remaining} {oi.unit} is dispatched and not yet invoiced."})
            discount = line.get("discount_percent")
            discount = oi.discount_percent if discount is None else Decimal(discount)
            priced.append({
                "product": oi.product, "unit": oi.unit, "quantity": qty, "unit_price": oi.unit_price,
                "discount_percent": discount, "sales_order_item": oi,
            })
    else:
        for line in lines:
            qty = Decimal(line["quantity"])
            if qty <= 0:
                raise ValidationError({"lines": "Quantities must be greater than zero."})
        line_prices = price_lines(customer, [
            {"product": l["product"], "quantity": l["quantity"], "discount_percent": l.get("discount_percent") or ZERO}
            for l in lines
        ])[0]
        for line, p in zip(lines, line_prices):
            priced.append({
                "product": line["product"], "unit": line["product"].unit, "quantity": Decimal(line["quantity"]),
                "unit_price": p["unit_price"], "discount_percent": Decimal(line.get("discount_percent") or ZERO),
                "sales_order_item": None,
            })

    invoice.items.all().delete()
    rows = []
    for p in priced:
        amounts = line_amounts(p["quantity"], p["unit_price"], p["discount_percent"], p["product"].gst_percent, intra)
        rows.append(InvoiceItem(
            invoice=invoice, sales_order_item=p["sales_order_item"], product=p["product"],
            product_sku=p["product"].sku, product_name=p["product"].name, hsn_code=p["product"].hsn_code,
            unit=p["unit"], quantity=p["quantity"], unit_price=p["unit_price"],
            discount_percent=p["discount_percent"], **amounts,
        ))
    InvoiceItem.objects.bulk_create(rows)
    totals = invoice_totals([{
        "gross_amount": r.gross_amount, "discount_amount": r.discount_amount, "taxable_amount": r.taxable_amount,
        "cgst_amount": r.cgst_amount, "sgst_amount": r.sgst_amount, "igst_amount": r.igst_amount,
    } for r in rows])
    for field, value in totals.items():
        setattr(invoice, field, value)
    invoice.amount_in_words = amount_in_words(totals["grand_total"])
    invoice.save()
    return invoice


def _snapshot_header(invoice, customer, address):
    invoice.customer = customer
    invoice.billing_name = customer.company_name
    invoice.billing_address = customer.billing_address
    invoice.customer_gstin = customer.gstin
    invoice.delivery_address = _address_text(address, customer)


@transaction.atomic
def create_invoice(*, customer, sales_order=None, invoice_date=None, notes="", lines, delivery_address=None, user=None):
    """Direct invoice when there is no order; otherwise lines must come from the order."""
    company = CompanySettings.load()
    if sales_order is not None:
        if sales_order.customer_id != customer.pk:
            raise ValidationError({"customer": "The order belongs to a different customer."})
        if sales_order.status == SalesOrder.Status.CANCELLED:
            raise ValidationError({"sales_order": "Cancelled orders cannot be invoiced."})
    address = delivery_address or (sales_order.delivery_address if sales_order else None) or _default_address(customer)
    invoice = Invoice(
        sales_order=sales_order, invoice_date=invoice_date or timezone.localdate(), notes=notes, created_by=user,
    )
    _snapshot_header(invoice, customer, address)
    invoice.save()
    return _apply_lines(invoice, lines, company)


@transaction.atomic
def create_from_order(order, user=None):
    """Invoice everything on the order that has been dispatched but not yet invoiced."""
    if order.status == SalesOrder.Status.CANCELLED:
        raise ValidationError({"sales_order": "Cancelled orders cannot be invoiced."})
    lines = []
    for oi in order.items.select_related("product"):
        remaining = _order_remaining(oi)
        if remaining > 0:
            lines.append({"product": oi.product, "quantity": remaining, "discount_percent": oi.discount_percent,
                          "sales_order_item": oi})
    if not lines:
        raise ValidationError({"sales_order": "Nothing has been dispatched on this order that is not already invoiced."})
    return create_invoice(customer=order.customer, sales_order=order, lines=lines, user=user)


@transaction.atomic
def update_draft(invoice, *, invoice_date=None, notes=None, lines=None, delivery_address=None):
    if not invoice.is_editable:
        raise ValidationError("Finalized invoices cannot be changed. Cancel and reissue instead.")
    company = CompanySettings.load()
    if invoice_date is not None:
        invoice.invoice_date = invoice_date
    if notes is not None:
        invoice.notes = notes
    if delivery_address is not None or lines is not None:
        _snapshot_header(invoice, invoice.customer, delivery_address or _default_address(invoice.customer))
    invoice.save()
    if lines is not None:
        _apply_lines(invoice, lines, company)
    return invoice


@transaction.atomic
def finalize(invoice_id, user=None):
    """Assign the invoice number, lock the lines and record the quantities as invoiced."""
    invoice = Invoice.objects.select_for_update().select_related("customer").get(pk=invoice_id)
    if invoice.status != Invoice.Status.DRAFT:
        raise ValidationError({"status": f"Only drafts can be finalized (this one is {invoice.get_status_display()})."})
    items = list(invoice.items.all())
    if not items:
        raise ValidationError({"lines": "Add at least one product before finalizing."})

    for item in items:
        if item.sales_order_item_id is not None:
            oi = SalesOrderItem.objects.select_for_update().get(pk=item.sales_order_item_id)
            if oi.qty_invoiced + item.quantity > oi.qty_dispatched:
                raise ValidationError({"lines": f"{oi.product.sku}: the order's dispatched quantity has changed. Edit the draft."})
            oi.qty_invoiced += item.quantity
            oi.save(update_fields=["qty_invoiced"])

    company = CompanySettings.load()
    invoice.assign_number()
    invoice.status = Invoice.Status.FINALIZED
    invoice.finalized_at = timezone.now()
    invoice.finalized_by = user
    invoice.terms = company.invoice_terms
    invoice.due_date = invoice.invoice_date + timedelta(days=invoice.customer.payment_terms_days)
    invoice.save()
    return invoice


@transaction.atomic
def cancel(invoice_id, user=None, *, reason):
    """Cancel a finalized invoice. The number stays used and the record stays for audit."""
    invoice = Invoice.objects.select_for_update().get(pk=invoice_id)
    if invoice.status != Invoice.Status.FINALIZED:
        raise ValidationError({"status": "Only finalized invoices can be cancelled. Delete drafts instead."})
    if not reason or not reason.strip():
        raise ValidationError({"reason": "Give a reason for cancelling the invoice."})
    if invoice.amount_paid > 0:
        raise ValidationError({"status": "This invoice has payments recorded against it. Reverse them before cancelling."})
    for item in invoice.items.all():
        if item.sales_order_item_id is not None:
            oi = SalesOrderItem.objects.select_for_update().get(pk=item.sales_order_item_id)
            oi.qty_invoiced = max(ZERO, oi.qty_invoiced - item.quantity)
            oi.save(update_fields=["qty_invoiced"])
    invoice.status = Invoice.Status.CANCELLED
    invoice.cancelled_at = timezone.now()
    invoice.cancelled_by = user
    invoice.cancel_reason = reason.strip()
    invoice.save()
    return invoice
