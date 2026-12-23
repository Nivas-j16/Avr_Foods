"""
Report definitions. Each builder returns (columns, rows). Money and number columns are
totalled automatically. Percent and text columns are not.
"""
from datetime import timedelta
from decimal import Decimal

from django.db.models import Count, F, Q, Sum
from django.db.models.functions import TruncDay, TruncMonth, TruncWeek
from django.utils import timezone

from apps.billing.models import Invoice, InvoiceItem
from apps.customers.models import Customer
from apps.inventory.models import FinishedGoodsStock, RawMaterialStock, StockMovement
from apps.payments.models import Payment
from apps.payments import services as payments
from apps.production.models import ProductionBatch, ProductionPlan
from apps.purchases.models import PurchaseOrder, PurchaseOrderItem
from apps.suppliers.models import Supplier

ZERO = Decimal("0")
HUNDRED = Decimal("100")


def col(key, label, kind="text"):
    return {"key": key, "label": label, "kind": kind}


def pct(part, whole):
    return (Decimal(part) * HUNDRED / Decimal(whole)).quantize(Decimal("0.01")) if whole else ZERO


def _inv_status_label(code):
    return dict(Invoice.Status.choices).get(code, code)


# ---------------------------------------------------------------- Sales

def sales_period(p):
    trunc = {"day": TruncDay, "week": TruncWeek, "month": TruncMonth}.get(p.group, TruncMonth)
    qs = Invoice.objects.filter(status=Invoice.Status.FINALIZED, invoice_date__range=(p.date_from, p.date_to))
    if p.customer:
        qs = qs.filter(customer=p.customer)
    rows = (
        qs.annotate(period=trunc("invoice_date")).values("period")
        .annotate(invoices=Count("id"), taxable=Sum("taxable_total"), gst=Sum("gst_total"), total=Sum("grand_total"))
        .order_by("period")
    )
    return [col("period", "Period", "date"), col("invoices", "Invoices", "number"), col("taxable", "Taxable value", "money"),
            col("gst", "GST", "money"), col("total", "Total", "money")], [
        {"period": r["period"], "invoices": r["invoices"], "taxable": r["taxable"], "gst": r["gst"], "total": r["total"]}
        for r in rows
    ]


def sales_customers(p):
    qs = Invoice.objects.filter(status=Invoice.Status.FINALIZED, invoice_date__range=(p.date_from, p.date_to))
    if p.customer:
        qs = qs.filter(customer=p.customer)
    rows = (
        qs.values("customer__company_name", "customer__customer_code")
        .annotate(invoices=Count("id"), taxable=Sum("taxable_total"), total=Sum("grand_total"),
                  paid=Sum("amount_paid"), balance=Sum(F("grand_total") - F("amount_paid")))
        .order_by("-total")
    )
    return [col("customer", "Customer"), col("code", "Customer ID"), col("invoices", "Invoices", "number"),
            col("taxable", "Taxable value", "money"), col("total", "Total sales", "money"),
            col("paid", "Received", "money"), col("balance", "Outstanding", "money")], [
        {"customer": r["customer__company_name"], "code": r["customer__customer_code"], "invoices": r["invoices"],
         "taxable": r["taxable"], "total": r["total"], "paid": r["paid"], "balance": r["balance"]} for r in rows
    ]


def sales_products(p):
    qs = InvoiceItem.objects.filter(invoice__status=Invoice.Status.FINALIZED,
                                    invoice__invoice_date__range=(p.date_from, p.date_to))
    if p.customer:
        qs = qs.filter(invoice__customer=p.customer)
    if p.product:
        qs = qs.filter(product=p.product)
    rows = (
        qs.values("product_sku", "product_name", "unit")
        .annotate(quantity=Sum("quantity"), taxable=Sum("taxable_amount"), total=Sum("line_total"))
        .order_by("-total")
    )
    return [col("sku", "SKU"), col("product", "Product"), col("unit", "Unit"), col("quantity", "Quantity", "number"),
            col("taxable", "Taxable value", "money"), col("gst", "GST", "money"), col("total", "Total", "money")], [
        {"sku": r["product_sku"], "product": r["product_name"], "unit": r["unit"], "quantity": r["quantity"],
         "taxable": r["taxable"], "gst": r["total"] - r["taxable"], "total": r["total"]} for r in rows
    ]


def sales_invoices(p):
    qs = Invoice.objects.exclude(status=Invoice.Status.DRAFT).filter(invoice_date__range=(p.date_from, p.date_to)).select_related("customer")
    if p.customer:
        qs = qs.filter(customer=p.customer)
    rows = []
    for inv in qs.order_by("invoice_date", "invoice_number"):
        rows.append({
            "number": inv.invoice_number, "date": inv.invoice_date, "customer": inv.billing_name,
            "status": _inv_status_label(inv.status), "taxable": inv.taxable_total, "gst": inv.gst_total,
            "total": inv.grand_total, "paid": inv.amount_paid, "balance": inv.grand_total - inv.amount_paid,
            "payment": inv.payment_status.replace("_", " ").title(),
        })
    return [col("number", "Invoice no."), col("date", "Date", "date"), col("customer", "Customer"),
            col("status", "Status"), col("taxable", "Taxable", "money"), col("gst", "GST", "money"),
            col("total", "Total", "money"), col("paid", "Paid", "money"), col("balance", "Balance", "money"),
            col("payment", "Payment")], rows


def sales_outstanding(p):
    qs = Invoice.objects.filter(status=Invoice.Status.FINALIZED).exclude(amount_paid__gte=F("grand_total")).select_related("customer")
    if p.customer:
        qs = qs.filter(customer=p.customer)
    rows = []
    for inv in qs.order_by("due_date", "invoice_date"):
        rows.append({
            "number": inv.invoice_number, "date": inv.invoice_date, "due": inv.due_date, "customer": inv.billing_name,
            "total": inv.grand_total, "paid": inv.amount_paid, "balance": inv.grand_total - inv.amount_paid,
            "payment": inv.payment_status.replace("_", " ").title(),
        })
    return [col("number", "Invoice no."), col("date", "Invoice date", "date"), col("due", "Due date", "date"),
            col("customer", "Customer"), col("total", "Total", "money"), col("paid", "Paid", "money"),
            col("balance", "Balance", "money"), col("payment", "Status")], rows


# ---------------------------------------------------------------- Production

def production_daily(p):
    qs = ProductionBatch.objects.filter(status=ProductionBatch.Status.COMPLETED, completed_at__date__range=(p.date_from, p.date_to))
    if p.product:
        qs = qs.filter(product=p.product)
    rows = (
        qs.annotate(day=TruncDay("completed_at")).values("day")
        .annotate(batches=Count("id"), planned=Sum("planned_qty"), actual=Sum("actual_qty"), wastage=Sum("wastage_qty"))
        .order_by("day")
    )
    return [col("day", "Date", "date"), col("batches", "Batches", "number"), col("planned", "Planned", "number"),
            col("actual", "Actual", "number"), col("wastage", "Wastage", "number"), col("efficiency", "Efficiency %", "percent")], [
        {"day": r["day"].date() if hasattr(r["day"], "date") else r["day"], "batches": r["batches"], "planned": r["planned"],
         "actual": r["actual"], "wastage": r["wastage"], "efficiency": pct(r["actual"], r["planned"])} for r in rows
    ]


def production_products(p):
    qs = ProductionBatch.objects.filter(status=ProductionBatch.Status.COMPLETED, manufacturing_date__range=(p.date_from, p.date_to))
    if p.product:
        qs = qs.filter(product=p.product)
    rows = (
        qs.values("product__sku", "product__name", "product__unit")
        .annotate(batches=Count("id"), planned=Sum("planned_qty"), actual=Sum("actual_qty"), wastage=Sum("wastage_qty"))
        .order_by("product__name")
    )
    return [col("sku", "SKU"), col("product", "Product"), col("unit", "Unit"), col("batches", "Batches", "number"),
            col("planned", "Planned", "number"), col("actual", "Actual", "number"), col("wastage", "Wastage", "number"),
            col("efficiency", "Efficiency %", "percent"), col("wastage_pct", "Wastage %", "percent")], [
        {"sku": r["product__sku"], "product": r["product__name"], "unit": r["product__unit"], "batches": r["batches"],
         "planned": r["planned"], "actual": r["actual"], "wastage": r["wastage"],
         "efficiency": pct(r["actual"], r["planned"]), "wastage_pct": pct(r["wastage"], r["actual"] + r["wastage"])}
        for r in rows
    ]


def production_batches(p):
    qs = ProductionBatch.objects.filter(manufacturing_date__range=(p.date_from, p.date_to)).select_related("product")
    if p.product:
        qs = qs.filter(product=p.product)
    rows = [{
        "batch": b.batch_number, "product": b.product.name, "made": b.manufacturing_date, "expiry": b.expiry_date,
        "planned": b.planned_qty, "actual": b.actual_qty, "wastage": b.wastage_qty,
        "status": b.get_status_display(), "qc": b.get_qc_status_display(),
    } for b in qs.order_by("-manufacturing_date", "-id")]
    return [col("batch", "Batch"), col("product", "Product"), col("made", "Made on", "date"), col("expiry", "Expiry", "date"),
            col("planned", "Planned", "number"), col("actual", "Actual", "number"), col("wastage", "Wastage", "number"),
            col("status", "Status"), col("qc", "QC")], rows


def production_plans(p):
    qs = ProductionPlan.objects.filter(production_date__range=(p.date_from, p.date_to)).select_related("product")
    if p.product:
        qs = qs.filter(product=p.product)
    rows = []
    for plan in qs.order_by("-production_date"):
        done = plan.batches.filter(status=ProductionBatch.Status.COMPLETED).aggregate(t=Sum("actual_qty"))["t"] or ZERO
        rows.append({
            "plan": plan.plan_number, "product": plan.product.name, "date": plan.production_date,
            "planned": plan.planned_qty, "completed": done, "variance": done - plan.planned_qty,
            "achieved": pct(done, plan.planned_qty), "status": plan.get_status_display(),
        })
    return [col("plan", "Plan"), col("product", "Product"), col("date", "Date", "date"), col("planned", "Planned", "number"),
            col("completed", "Completed", "number"), col("variance", "Variance", "number"),
            col("achieved", "Achieved %", "percent"), col("status", "Status")], rows


# ---------------------------------------------------------------- Inventory

def inventory_raw(p):
    qs = RawMaterialStock.objects.values(
        "raw_material__code", "raw_material__name", "raw_material__unit",
        "raw_material__minimum_stock_level", "raw_material__purchase_rate",
    ).annotate(quantity=Sum("quantity")).order_by("raw_material__name")
    rows = []
    for r in qs:
        low = r["quantity"] <= r["raw_material__minimum_stock_level"]
        rows.append({
            "code": r["raw_material__code"], "name": r["raw_material__name"], "unit": r["raw_material__unit"],
            "quantity": r["quantity"], "minimum": r["raw_material__minimum_stock_level"],
            "value": r["quantity"] * r["raw_material__purchase_rate"], "status": "Low" if low else "OK",
        })
    return [col("code", "Code"), col("name", "Material"), col("unit", "Unit"), col("quantity", "On hand", "number"),
            col("minimum", "Minimum", "number"), col("value", "Value", "money"), col("status", "Status")], rows


def _fg_rows(p):
    return FinishedGoodsStock.objects.values(
        "batch__batch_number", "batch__product__sku", "batch__product__name", "batch__product__unit",
        "batch__expiry_date", "batch__product__standard_purchase_cost",
    ).annotate(quantity=Sum("quantity"), reserved=Sum("reserved_qty")).filter(quantity__gt=0)


def inventory_finished(p):
    products = {}
    for r in _fg_rows(p):
        key = r["batch__product__sku"]
        entry = products.setdefault(key, {"sku": key, "product": r["batch__product__name"], "unit": r["batch__product__unit"],
                                          "quantity": ZERO, "reserved": ZERO, "value": ZERO})
        entry["quantity"] += r["quantity"]
        entry["reserved"] += r["reserved"]
        entry["value"] += r["quantity"] * r["batch__product__standard_purchase_cost"]
    rows = []
    for e in sorted(products.values(), key=lambda x: x["product"]):
        e["free"] = e["quantity"] - e["reserved"]
        rows.append(e)
    return [col("sku", "SKU"), col("product", "Product"), col("unit", "Unit"), col("quantity", "On hand", "number"),
            col("reserved", "Reserved", "number"), col("free", "Available", "number"), col("value", "Value at cost", "money")], rows


def inventory_batches(p):
    today = timezone.localdate()
    rows = []
    for r in _fg_rows(p).order_by("batch__expiry_date", "batch__batch_number"):
        days = (r["batch__expiry_date"] - today).days
        status = "Expired" if days < 0 else ("Expiring soon" if days <= 7 else "OK")
        rows.append({
            "batch": r["batch__batch_number"], "product": r["batch__product__name"], "expiry": r["batch__expiry_date"],
            "days": days, "quantity": r["quantity"], "reserved": r["reserved"], "status": status,
        })
    return [col("batch", "Batch"), col("product", "Product"), col("expiry", "Expiry", "date"), col("days", "Days left", "number"),
            col("quantity", "On hand", "number"), col("reserved", "Reserved", "number"), col("status", "Status")], rows


def inventory_expiry(p):
    """Batches already expired or expiring within p.days."""
    columns, all_rows = inventory_batches(p)
    horizon = timezone.localdate() + timedelta(days=p.days)
    return columns, [r for r in all_rows if r["expiry"] <= horizon]


def inventory_movements(p):
    qs = StockMovement.objects.filter(created_at__date__range=(p.date_from, p.date_to)).select_related(
        "raw_material", "batch", "warehouse", "created_by")
    if p.product:
        qs = qs.filter(batch__product=p.product)
    rows = [{
        "date": m.created_at.date(), "item": m.raw_material.code if m.raw_material_id else m.batch.batch_number,
        "type": m.get_movement_type_display(), "warehouse": m.warehouse.code, "quantity": m.quantity,
        "reference": m.reference, "by": m.created_by.username if m.created_by_id else "",
    } for m in qs.order_by("-created_at", "-id")]
    return [col("date", "Date", "date"), col("item", "Item"), col("type", "Type"), col("warehouse", "Warehouse"),
            col("quantity", "Quantity", "number"), col("reference", "Reference"), col("by", "By")], rows


def inventory_valuation(p):
    rows = []
    for r in RawMaterialStock.objects.values("raw_material__code", "raw_material__name", "raw_material__purchase_rate").annotate(quantity=Sum("quantity")):
        rows.append({"kind": "Raw material", "item": f"{r['raw_material__code']} {r['raw_material__name']}",
                     "quantity": r["quantity"], "rate": r["raw_material__purchase_rate"],
                     "value": r["quantity"] * r["raw_material__purchase_rate"]})
    for r in _fg_rows(p):
        rows.append({"kind": "Finished goods", "item": f"{r['batch__batch_number']} {r['batch__product__name']}",
                     "quantity": r["quantity"], "rate": r["batch__product__standard_purchase_cost"],
                     "value": r["quantity"] * r["batch__product__standard_purchase_cost"]})
    return [col("kind", "Type"), col("item", "Item"), col("quantity", "Quantity", "number"), col("rate", "Rate", "money"),
            col("value", "Value", "money")], rows


# ---------------------------------------------------------------- Purchases

def purchase_suppliers(p):
    qs = PurchaseOrder.objects.filter(purchase_date__range=(p.date_from, p.date_to)).exclude(
        status__in=[PurchaseOrder.Status.DRAFT, PurchaseOrder.Status.CANCELLED])
    if p.supplier:
        qs = qs.filter(supplier=p.supplier)
    rows = (
        qs.values("supplier__name", "supplier__code")
        .annotate(purchases=Count("id"), taxable=Sum("taxable_total"), gst=Sum("gst_total"), total=Sum("grand_total"))
        .order_by("-total")
    )
    return [col("supplier", "Supplier"), col("code", "Supplier ID"), col("purchases", "Purchases", "number"),
            col("taxable", "Taxable", "money"), col("gst", "GST", "money"), col("total", "Total", "money")], [
        {"supplier": r["supplier__name"], "code": r["supplier__code"], "purchases": r["purchases"],
         "taxable": r["taxable"], "gst": r["gst"], "total": r["total"]} for r in rows
    ]


def purchase_summary(p):
    qs = PurchaseOrder.objects.filter(purchase_date__range=(p.date_from, p.date_to))
    rows = []
    for code, label in PurchaseOrder.Status.choices:
        sub = qs.filter(status=code)
        rows.append({"status": label, "count": sub.count(), "total": sub.aggregate(t=Sum("grand_total"))["t"] or ZERO})
    return [col("status", "Status"), col("count", "Purchases", "number"), col("total", "Value", "money")], rows


def purchase_pending(p):
    qs = PurchaseOrder.objects.filter(status__in=[PurchaseOrder.Status.ORDERED, PurchaseOrder.Status.PARTIALLY_RECEIVED]).select_related("supplier")
    if p.supplier:
        qs = qs.filter(supplier=p.supplier)
    rows = []
    for po in qs.order_by("expected_delivery_date", "purchase_date"):
        pending_qty = ZERO
        pending_value = ZERO
        for item in po.items.all():
            left = item.quantity - item.received_qty
            if left > 0:
                pending_qty += left
                pending_value += item.line_total * left / item.quantity
        rows.append({
            "po": po.po_number, "supplier": po.supplier.name, "purchase_date": po.purchase_date,
            "expected": po.expected_delivery_date, "status": po.get_status_display(),
            "pending_qty": pending_qty, "pending_value": pending_value.quantize(Decimal("0.01")),
        })
    return [col("po", "PO"), col("supplier", "Supplier"), col("purchase_date", "Ordered", "date"),
            col("expected", "Expected", "date"), col("status", "Status"), col("pending_qty", "Pending qty", "number"),
            col("pending_value", "Pending value", "money")], rows


# ---------------------------------------------------------------- Finance

def finance_customer_outstanding(p):
    customers = Customer.objects.filter(Q(invoices__status=Invoice.Status.FINALIZED) | Q(payments__is_void=False)).distinct().order_by("company_name")
    if p.customer:
        customers = customers.filter(pk=p.customer.pk)
    today = timezone.localdate()
    rows = []
    for c in customers:
        outstanding = payments.customer_outstanding(c)
        overdue = (Invoice.objects.filter(customer=c, status=Invoice.Status.FINALIZED, due_date__lt=today)
                   .aggregate(t=Sum(F("grand_total") - F("amount_paid")))["t"] or ZERO)
        last = Payment.objects.filter(customer=c, is_void=False).order_by("-payment_date").values_list("payment_date", flat=True).first()
        if outstanding == 0 and overdue == 0:
            continue
        rows.append({"customer": c.company_name, "code": c.customer_code, "outstanding": outstanding,
                     "overdue": max(ZERO, overdue), "last_payment": last})
    return [col("customer", "Customer"), col("code", "Customer ID"), col("outstanding", "Outstanding", "money"),
            col("overdue", "Overdue invoices", "money"), col("last_payment", "Last payment", "date")], rows


def finance_collections(p):
    qs = Payment.objects.filter(is_void=False, payment_date__range=(p.date_from, p.date_to))
    if p.customer:
        qs = qs.filter(customer=p.customer)
    rows = [{"method": dict(Payment.Method.choices)[r["payment_method"]], "count": r["count"], "amount": r["amount"]}
            for r in qs.values("payment_method").annotate(count=Count("id"), amount=Sum("payment_amount")).order_by("-amount")]
    return [col("method", "Payment method"), col("count", "Receipts", "number"), col("amount", "Amount", "money")], rows


def finance_ledger(p):
    if p.customer is None:
        raise ValueError("Choose a customer to view the ledger.")
    ledger = payments.customer_ledger(p.customer, p.date_from, p.date_to)
    rows = [{"date": r["date"], "reference": r["reference"], "description": r["description"],
             "debit": r["debit"], "credit": r["credit"], "balance": r["balance"]} for r in ledger["rows"]]
    rows.insert(0, {"date": p.date_from, "reference": "", "description": "Opening balance", "debit": ZERO,
                    "credit": ZERO, "balance": ledger["opening"]})
    return [col("date", "Date", "date"), col("reference", "Reference"), col("description", "Description"),
            col("debit", "Debit", "money"), col("credit", "Credit", "money"), col("balance", "Balance", "money")], rows


def finance_supplier_outstanding(p):
    suppliers = Supplier.objects.order_by("name")
    if p.supplier:
        suppliers = suppliers.filter(pk=p.supplier.pk)
    rows = []
    for s in suppliers:
        bal = payments.supplier_payable(s)
        if bal["payable"] == 0 and bal["paid"] == 0:
            continue
        rows.append({"supplier": s.name, "code": s.code, "payable": bal["payable"], "paid": bal["paid"], "balance": bal["balance"]})
    return [col("supplier", "Supplier"), col("code", "Supplier ID"), col("payable", "Goods received", "money"),
            col("paid", "Paid", "money"), col("balance", "Balance", "money")], rows


def finance_gst(p):
    qs = InvoiceItem.objects.filter(invoice__status=Invoice.Status.FINALIZED,
                                    invoice__invoice_date__range=(p.date_from, p.date_to))
    rows = []
    for r in qs.values("gst_percent", "invoice__supply_type").annotate(
            taxable=Sum("taxable_amount"), cgst=Sum("cgst_amount"), sgst=Sum("sgst_amount"), igst=Sum("igst_amount")
    ).order_by("gst_percent", "invoice__supply_type"):
        rows.append({
            "rate": r["gst_percent"], "supply": "CGST + SGST" if r["invoice__supply_type"] == "INTRA" else "IGST",
            "taxable": r["taxable"], "cgst": r["cgst"], "sgst": r["sgst"], "igst": r["igst"],
            "tax": r["cgst"] + r["sgst"] + r["igst"],
        })
    return [col("rate", "GST rate", "percent"), col("supply", "Supply"), col("taxable", "Taxable value", "money"),
            col("cgst", "CGST", "money"), col("sgst", "SGST", "money"), col("igst", "IGST", "money"),
            col("tax", "Total GST", "money")], rows


# ---------------------------------------------------------------- Catalogue

CATALOGUE = [
    ("sales", "Sales", [
        ("sales-period", "Sales by day, week or month", sales_period, ["date_range", "group", "customer"]),
        ("sales-customers", "Customer-wise sales", sales_customers, ["date_range", "customer"]),
        ("sales-products", "Product-wise sales", sales_products, ["date_range", "customer", "product"]),
        ("sales-invoices", "Invoice summary register", sales_invoices, ["date_range", "customer"]),
        ("sales-outstanding", "Outstanding invoices", sales_outstanding, ["customer"]),
    ]),
    ("production", "Production", [
        ("production-daily", "Daily production", production_daily, ["date_range", "product"]),
        ("production-products", "Product-wise production, efficiency and wastage", production_products, ["date_range", "product"]),
        ("production-batches", "Batch-wise production", production_batches, ["date_range", "product"]),
        ("production-plans", "Planned versus actual", production_plans, ["date_range", "product"]),
    ]),
    ("inventory", "Inventory", [
        ("inventory-raw", "Raw material stock", inventory_raw, []),
        ("inventory-finished", "Finished goods stock by product", inventory_finished, []),
        ("inventory-batches", "Batch-wise stock and expiry", inventory_batches, []),
        ("inventory-expiry", "Expiry report", inventory_expiry, ["days"]),
        ("inventory-movements", "Stock movement", inventory_movements, ["date_range", "product"]),
        ("inventory-valuation", "Stock valuation", inventory_valuation, []),
    ]),
    ("purchases", "Purchases", [
        ("purchase-suppliers", "Supplier-wise purchases", purchase_suppliers, ["date_range", "supplier"]),
        ("purchase-summary", "Purchase summary", purchase_summary, ["date_range"]),
        ("purchase-pending", "Pending purchase orders", purchase_pending, ["supplier"]),
    ]),
    ("finance", "Finance", [
        ("finance-customer-outstanding", "Customer outstanding", finance_customer_outstanding, ["customer"]),
        ("finance-collections", "Payment collection", finance_collections, ["date_range", "customer"]),
        ("finance-ledger", "Customer ledger (statement)", finance_ledger, ["date_range", "customer"]),
        ("finance-supplier-outstanding", "Supplier outstanding", finance_supplier_outstanding, ["supplier"]),
        ("finance-gst", "GST summary", finance_gst, ["date_range"]),
    ]),
]
