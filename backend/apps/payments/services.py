"""
Manual payment recording and balances.

Payments are recorded after they were received outside the software. A payment can be
split across invoices, and kept unallocated (an advance) until allocated.
Voiding a payment reverses its allocations but keeps the record for audit.
"""
from datetime import timedelta
from decimal import Decimal

from django.db import transaction
from django.db.models import Sum
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.billing.models import Invoice
from common.utils import money

from .models import Payment, PaymentAllocation, SupplierPayment

ZERO = Decimal("0")


def unallocated_amount(payment):
    if payment.is_void:
        return ZERO
    used = payment.allocations.aggregate(t=Sum("allocated_amount"))["t"] or ZERO
    return payment.payment_amount - used


def refresh_invoice_paid(invoice):
    """Recalculate amount_paid from the live allocations of non-void payments."""
    total = PaymentAllocation.objects.filter(invoice=invoice, payment__is_void=False).aggregate(t=Sum("allocated_amount"))["t"] or ZERO
    invoice.amount_paid = total
    invoice.save(update_fields=["amount_paid", "updated_at"])
    return invoice


def _allocate(payment, invoice_id, amount):
    amount = money(amount)
    if amount <= 0:
        raise ValidationError({"allocations": "Allocated amounts must be greater than zero."})
    invoice = Invoice.objects.select_for_update().get(pk=invoice_id)
    if invoice.customer_id != payment.customer_id:
        raise ValidationError({"allocations": f"{invoice.invoice_number} belongs to a different customer."})
    if invoice.status != Invoice.Status.FINALIZED:
        raise ValidationError({"allocations": "Payments can only be applied to finalized invoices."})
    balance = invoice.grand_total - invoice.amount_paid
    if amount > balance:
        raise ValidationError({"allocations": f"{invoice.invoice_number} has only {balance} outstanding."})
    if amount > unallocated_amount(payment):
        raise ValidationError({"allocations": "The allocations exceed the unallocated part of this payment."})
    PaymentAllocation.objects.create(payment=payment, invoice=invoice, allocated_amount=amount)
    refresh_invoice_paid(invoice)


@transaction.atomic
def record_payment(*, customer, payment_date, amount, method, reference="", notes="", allocations=(), user=None):
    """allocations: list of {invoice: Invoice, amount: Decimal}. Any remainder stays unallocated."""
    amount = money(amount)
    if amount <= 0:
        raise ValidationError({"payment_amount": "Enter an amount greater than zero."})
    total = sum((money(a["amount"]) for a in allocations), ZERO)
    if total > amount:
        raise ValidationError({"allocations": "The allocations add up to more than the payment amount."})
    payment = Payment.objects.create(
        customer=customer, payment_date=payment_date, payment_amount=amount, payment_method=method,
        reference_number=reference, notes=notes, recorded_by=user,
    )
    for a in allocations:
        _allocate(payment, a["invoice"].pk, a["amount"])
    return payment


@transaction.atomic
def allocate_existing(payment_id, invoice_id, amount):
    payment = Payment.objects.select_for_update().get(pk=payment_id)
    if payment.is_void:
        raise ValidationError({"payment": "This payment has been voided."})
    _allocate(payment, invoice_id, amount)
    return payment


@transaction.atomic
def auto_allocate(payment_id):
    """Apply the unallocated part to the customer's oldest open invoices first."""
    payment = Payment.objects.select_for_update().get(pk=payment_id)
    if payment.is_void:
        raise ValidationError({"payment": "This payment has been voided."})
    open_invoices = (
        Invoice.objects.select_for_update()
        .filter(customer=payment.customer, status=Invoice.Status.FINALIZED)
        .order_by("due_date", "invoice_date", "id")
    )
    applied = []
    for invoice in open_invoices:
        remaining = unallocated_amount(payment)
        balance = invoice.grand_total - invoice.amount_paid
        if remaining <= 0:
            break
        if balance <= 0:
            continue
        take = min(remaining, balance)
        _allocate(payment, invoice.pk, take)
        applied.append({"invoice": invoice.invoice_number, "amount": str(take)})
    return applied


@transaction.atomic
def void_payment(payment_id, user, reason):
    if not reason or not reason.strip():
        raise ValidationError({"reason": "Give a reason for voiding the payment."})
    payment = Payment.objects.select_for_update().get(pk=payment_id)
    if payment.is_void:
        raise ValidationError({"payment": "This payment is already voided."})
    payment.is_void = True
    payment.void_reason = reason.strip()
    payment.voided_at = timezone.now()
    payment.voided_by = user
    payment.save()
    for allocation in payment.allocations.select_related("invoice"):
        invoice = Invoice.objects.select_for_update().get(pk=allocation.invoice_id)
        refresh_invoice_paid(invoice)
    return payment


# ---- Balances and ledgers -------------------------------------------------

def customer_outstanding(customer):
    """Invoices issued minus payments received (unallocated payments count as credit)."""
    invoiced = Invoice.objects.filter(customer=customer, status=Invoice.Status.FINALIZED).aggregate(t=Sum("grand_total"))["t"] or ZERO
    received = Payment.objects.filter(customer=customer, is_void=False).aggregate(t=Sum("payment_amount"))["t"] or ZERO
    return invoiced - received


def customer_ledger(customer, date_from=None, date_to=None):
    """Ledger rows in date order with a running balance. Opening balance is the balance before date_from."""
    entries = []
    for inv in Invoice.objects.filter(customer=customer, status=Invoice.Status.FINALIZED):
        entries.append({
            "kind": "INVOICE", "date": inv.invoice_date, "order": 0, "reference": inv.invoice_number,
            "description": "Tax invoice (" + ("CGST+SGST" if inv.supply_type == "INTRA" else "IGST") + ")",
            "debit": inv.grand_total, "credit": ZERO,
        })
    for p in Payment.objects.filter(customer=customer, is_void=False):
        entries.append({
            "kind": "PAYMENT", "date": p.payment_date, "order": 1, "reference": p.payment_number,
            "description": f"Payment by {p.get_payment_method_display()}" + (f" · ref {p.reference_number}" if p.reference_number else ""),
            "debit": ZERO, "credit": p.payment_amount,
        })
    entries.sort(key=lambda e: (e["date"], e["order"], e["reference"] or ""))

    opening = ZERO
    rows = []
    running = ZERO
    for e in entries:
        running += e["debit"] - e["credit"]
        if date_from and e["date"] < date_from:
            opening = running
            continue
        if date_to and e["date"] > date_to:
            continue
        rows.append({**e, "balance": running})
    return {"opening": opening, "rows": rows, "closing": running}


def supplier_paid(supplier):
    """Total paid to a supplier (voided payments excluded). Purchases are not tracked, so nothing is 'owed'."""
    paid = SupplierPayment.objects.filter(supplier=supplier, is_void=False).aggregate(t=Sum("payment_amount"))["t"] or ZERO
    return money(paid)


def supplier_ledger(supplier, date_from=None, date_to=None):
    """Payments made to a supplier, with a running total paid."""
    payments = SupplierPayment.objects.filter(supplier=supplier, is_void=False).order_by("payment_date", "payment_number")
    opening = ZERO
    rows = []
    running = ZERO
    for p in payments:
        running += p.payment_amount
        if date_from and p.payment_date < date_from:
            opening = running
            continue
        if date_to and p.payment_date > date_to:
            continue
        rows.append({
            "kind": "PAYMENT", "date": p.payment_date, "reference": p.payment_number,
            "description": f"Paid by {p.get_payment_method_display()}" + (f" · ref {p.reference_number}" if p.reference_number else ""),
            "amount": p.payment_amount, "total": running,
        })
    return {"opening": opening, "rows": rows, "closing": running}


@transaction.atomic
def record_supplier_payment(*, supplier, payment_date, amount, method, reference="", notes="", user=None):
    amount = money(amount)
    if amount <= 0:
        raise ValidationError({"payment_amount": "Enter an amount greater than zero."})
    return SupplierPayment.objects.create(
        supplier=supplier, payment_date=payment_date, payment_amount=amount, payment_method=method,
        reference_number=reference, notes=notes, recorded_by=user,
    )


@transaction.atomic
def void_supplier_payment(payment_id, user, reason):
    if not reason or not reason.strip():
        raise ValidationError({"reason": "Give a reason for voiding the payment."})
    payment = SupplierPayment.objects.select_for_update().get(pk=payment_id)
    if payment.is_void:
        raise ValidationError({"payment": "This payment is already voided."})
    payment.is_void = True
    payment.void_reason = reason.strip()
    payment.save(update_fields=["is_void", "void_reason", "updated_at"])
    return payment
