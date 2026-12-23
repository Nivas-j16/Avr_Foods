"""
Production workflow. Each step checks the batch state, locks it, and posts stock
changes through apps.inventory.services, all in one transaction.

  plan -> batch PLANNED -> start (IN_PROGRESS) -> record consumption
       -> record output (QUALITY_CHECK) -> quality check (PASSED | REJECTED)
       -> complete (COMPLETED, finished goods added to stock)
"""
from datetime import timedelta
from decimal import ROUND_HALF_UP, Decimal

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.inventory import services as stock
from apps.inventory.models import RawMaterialStock, StockMovement

from .models import BatchConsumption, ProductionBatch, ProductionPlan, RecipeItem

Status = ProductionBatch.Status
QC = ProductionBatch.QCStatus
QTY_QUANT = Decimal("0.001")


def requirement_lines(product, planned_qty):
    """Raw materials needed for a quantity of product, with stock available in the default warehouse."""
    warehouse = stock.default_warehouse()
    lines = []
    for item in RecipeItem.objects.filter(product=product).select_related("raw_material"):
        required = (Decimal(planned_qty) * item.quantity_per_unit).quantize(QTY_QUANT, rounding=ROUND_HALF_UP)
        balance = RawMaterialStock.objects.filter(warehouse=warehouse, raw_material=item.raw_material).first()
        available = balance.quantity if balance else Decimal("0")
        lines.append({
            "raw_material": item.raw_material,
            "required": required,
            "available": available,
            "shortage": max(Decimal("0"), required - available),
        })
    return lines


def next_batch_number(product, manufacturing_date):
    prefix = f"{product.sku}-{manufacturing_date:%y%m%d}"
    count = ProductionBatch.objects.filter(batch_number__startswith=prefix).count()
    return f"{prefix}-{count + 1:02d}"


@transaction.atomic
def create_batch(*, product, planned_qty, manufacturing_date, manufacturing_time=None, plan=None, user=None, notes=""):
    if not product.shelf_life_days:
        raise ValidationError({"product": "Set the product's shelf life before producing it."})
    if plan is not None and plan.product_id != product.pk:
        raise ValidationError({"plan": "The plan is for a different product."})
    expiry = manufacturing_date + timedelta(days=product.shelf_life_days)
    return ProductionBatch.objects.create(
        batch_number=next_batch_number(product, manufacturing_date),
        product=product,
        plan=plan,
        planned_qty=planned_qty,
        manufacturing_date=manufacturing_date,
        manufacturing_time=manufacturing_time,
        expiry_date=expiry,
        created_by=user,
        notes=notes,
    )


def _lock(batch_id, expected_statuses, message):
    # of=("self",) locks only the batch row; PostgreSQL cannot lock the nullable plan side of a join.
    batch = ProductionBatch.objects.select_for_update(of=("self",)).select_related("product", "plan").get(pk=batch_id)
    if batch.status not in expected_statuses:
        raise ValidationError({"status": message.format(status=batch.get_status_display())})
    return batch


@transaction.atomic
def start_batch(batch_id, user):
    batch = _lock(batch_id, [Status.PLANNED], "Only planned batches can be started (current: {status}).")
    lines = requirement_lines(batch.product, batch.planned_qty)
    if not lines:
        raise ValidationError({"product": f"{batch.product.sku} has no recipe. Add raw materials to its recipe first."})
    shortages = [l for l in lines if l["shortage"] > 0]
    if shortages:
        raise ValidationError({
            "raw_materials": [
                f"{l['raw_material'].code}: need {l['required']}, have {l['available']} {l['raw_material'].unit}."
                for l in shortages
            ]
        })
    BatchConsumption.objects.bulk_create([
        BatchConsumption(batch=batch, raw_material=l["raw_material"], planned_qty=l["required"])
        for l in lines
    ])
    batch.status = Status.IN_PROGRESS
    batch.started_at = timezone.now()
    batch.save(update_fields=["status", "started_at", "updated_at"])
    if batch.plan and batch.plan.status == ProductionPlan.Status.PLANNED:
        batch.plan.status = ProductionPlan.Status.IN_PROGRESS
        batch.plan.save(update_fields=["status", "updated_at"])
    return batch


@transaction.atomic
def record_consumption(batch_id, user, lines):
    """
    Post raw material consumption for an in-progress batch. lines: [{raw_material, actual_qty}].
    Materials not listed use their planned quantity. Can only be posted once per batch.
    """
    batch = _lock(batch_id, [Status.IN_PROGRESS], "Consumption can be recorded only while the batch is in progress (current: {status}).")
    if batch.consumption_posted:
        raise ValidationError({"consumption": "Consumption has already been recorded for this batch."})

    rows = {row.raw_material_id: row for row in BatchConsumption.objects.filter(batch=batch).select_related("raw_material")}
    actuals = {}
    for line in lines:
        material_id = line["raw_material"].pk
        if material_id not in rows:
            raise ValidationError({"lines": f"{line['raw_material'].code} is not part of this batch's recipe."})
        if line["actual_qty"] < 0:
            raise ValidationError({"lines": "Actual quantity cannot be negative."})
        actuals[material_id] = Decimal(line["actual_qty"])

    warehouse = stock.default_warehouse()
    for material_id, row in rows.items():
        actual = actuals.get(material_id, row.planned_qty)
        if actual > 0:
            stock.move_raw(
                row.raw_material, warehouse, -actual, StockMovement.Type.PRODUCTION_CONSUMPTION,
                user=user, reference=batch.batch_number, notes="Batch consumption",
            )
        row.actual_qty = actual
        row.save(update_fields=["actual_qty"])

    batch.consumption_posted = True
    batch.save(update_fields=["consumption_posted", "updated_at"])
    return batch


@transaction.atomic
def record_output(batch_id, user, actual_qty, wastage_qty, notes=""):
    """Record what was produced. Stock is not available until the batch is completed."""
    batch = _lock(batch_id, [Status.IN_PROGRESS], "Output can be recorded only while the batch is in progress (current: {status}).")
    if not batch.consumption_posted:
        raise ValidationError({"consumption": "Record raw material consumption before recording output."})
    if actual_qty <= 0:
        raise ValidationError({"actual_qty": "Output must be greater than zero."})
    batch.actual_qty = actual_qty
    batch.wastage_qty = wastage_qty
    batch.status = Status.QUALITY_CHECK
    batch.qc_status = QC.PENDING
    if notes:
        batch.notes = notes
    batch.save()
    return batch


@transaction.atomic
def quality_check(batch_id, user, passed, notes=""):
    batch = _lock(batch_id, [Status.QUALITY_CHECK], "Quality check applies only to batches awaiting QC (current: {status}).")
    batch.qc_status = QC.PASSED if passed else QC.FAILED
    batch.qc_notes = notes
    batch.qc_by = user
    batch.qc_at = timezone.now()
    # Passed batches stay in QUALITY_CHECK until completed; failed batches are rejected.
    if not passed:
        batch.status = Status.REJECTED
    batch.save()
    return batch


@transaction.atomic
def complete_batch(batch_id, user):
    """Passed batches add finished goods to the default warehouse. Rejected batches never reach stock."""
    batch = _lock(batch_id, [Status.QUALITY_CHECK], "Only batches that passed quality check can be completed (current: {status}).")
    if batch.qc_status != QC.PASSED:
        raise ValidationError({"qc_status": "The batch has not passed quality check."})
    if batch.actual_qty <= 0:
        raise ValidationError({"actual_qty": "Batch has no recorded output."})

    warehouse = stock.default_warehouse()
    stock.move_fg(batch, warehouse, batch.actual_qty, StockMovement.Type.PRODUCTION_OUTPUT,
                  user=user, reference=batch.batch_number, notes="Production output")
    batch.status = Status.COMPLETED
    batch.completed_at = timezone.now()
    batch.save(update_fields=["status", "completed_at", "updated_at"])

    plan = batch.plan
    if plan and plan.status != ProductionPlan.Status.COMPLETED:
        done = ProductionBatch.objects.filter(plan=plan, status=Status.COMPLETED).values_list("actual_qty", flat=True)
        if sum(done, Decimal("0")) >= plan.planned_qty:
            plan.status = ProductionPlan.Status.COMPLETED
            plan.save(update_fields=["status", "updated_at"])
    return batch


@transaction.atomic
def cancel_batch(batch_id, user):
    batch = _lock(batch_id, [Status.PLANNED], "Only planned batches can be cancelled (current: {status}).")
    batch.status = Status.CANCELLED
    batch.save(update_fields=["status", "updated_at"])
    return batch


@transaction.atomic
def cancel_plan(plan_id, user):
    plan = ProductionPlan.objects.select_for_update().get(pk=plan_id)
    if plan.status != ProductionPlan.Status.PLANNED:
        raise ValidationError({"status": "Only plans with no production started can be cancelled."})
    if plan.batches.exclude(status=Status.CANCELLED).exists():
        raise ValidationError({"status": "Cancel the plan's batches first."})
    plan.status = ProductionPlan.Status.CANCELLED
    plan.save(update_fields=["status", "updated_at"])
    return plan
