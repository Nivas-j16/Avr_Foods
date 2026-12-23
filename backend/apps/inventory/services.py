"""
All stock changes go through these functions. Each one locks the balance row,
refuses to go negative, and writes a StockMovement, inside one transaction.
"""
from decimal import Decimal

from django.db import transaction
from django.db.models import F
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from .models import FinishedGoodsStock, RawMaterialStock, StockMovement, Warehouse

ZERO = Decimal("0")


def default_warehouse():
    """The warehouse receipts and production output go to. Created if missing."""
    wh = Warehouse.objects.filter(is_default=True, is_active=True).first()
    if wh is None:
        wh, _ = Warehouse.objects.get_or_create(
            code="MAIN", defaults={"name": "Main warehouse", "is_default": True}
        )
    return wh


@transaction.atomic
def move_raw(material, warehouse, quantity, movement_type, *, user=None, reference="", notes=""):
    """Change raw material stock by a signed quantity. Raises if the balance would go negative."""
    quantity = Decimal(quantity)
    balance, _ = RawMaterialStock.objects.get_or_create(warehouse=warehouse, raw_material=material)
    balance = RawMaterialStock.objects.select_for_update().get(pk=balance.pk)
    new_qty = balance.quantity + quantity
    if new_qty < 0:
        raise ValidationError({
            "quantity": f"Not enough {material.code} in {warehouse.code}: {balance.quantity} {material.unit} available."
        })
    balance.quantity = new_qty
    balance.save(update_fields=["quantity", "updated_at"])
    StockMovement.objects.create(
        item_kind=StockMovement.ItemKind.RAW_MATERIAL, raw_material=material, warehouse=warehouse,
        quantity=quantity, movement_type=movement_type, reference=reference, notes=notes, created_by=user,
    )
    return balance


@transaction.atomic
def move_fg(batch, warehouse, quantity, movement_type, *, user=None, reference="", notes=""):
    """Change finished goods stock of one batch by a signed quantity."""
    quantity = Decimal(quantity)
    balance, _ = FinishedGoodsStock.objects.get_or_create(warehouse=warehouse, batch=batch)
    balance = FinishedGoodsStock.objects.select_for_update().get(pk=balance.pk)
    new_qty = balance.quantity + quantity
    if new_qty < balance.reserved_qty:
        raise ValidationError({
            "quantity": f"Batch {batch.batch_number} has {balance.free_qty} free in {warehouse.code}; "
                        f"the rest is reserved for dispatches."
        })
    balance.quantity = new_qty
    balance.save(update_fields=["quantity", "updated_at"])
    StockMovement.objects.create(
        item_kind=StockMovement.ItemKind.FINISHED_GOODS, batch=batch, warehouse=warehouse,
        quantity=quantity, movement_type=movement_type, reference=reference or batch.batch_number,
        notes=notes, created_by=user,
    )
    return balance


def _fg_balance_locked(batch, warehouse):
    balance, _ = FinishedGoodsStock.objects.get_or_create(warehouse=warehouse, batch=batch)
    return FinishedGoodsStock.objects.select_for_update().get(pk=balance.pk)


@transaction.atomic
def reserve_fg(batch, warehouse, quantity):
    """Promise free stock of a batch to a dispatch. It stays in the warehouse until dispatched."""
    quantity = Decimal(quantity)
    balance = _fg_balance_locked(batch, warehouse)
    if quantity > balance.free_qty:
        raise ValidationError({
            "quantity": f"Batch {batch.batch_number} has only {balance.free_qty} free to allocate."
        })
    balance.reserved_qty += quantity
    balance.save(update_fields=["reserved_qty", "updated_at"])
    return balance


@transaction.atomic
def release_fg(batch, warehouse, quantity):
    """Cancel a reservation, e.g. when a pending dispatch is cancelled."""
    balance = _fg_balance_locked(batch, warehouse)
    balance.reserved_qty = max(Decimal("0"), balance.reserved_qty - Decimal(quantity))
    balance.save(update_fields=["reserved_qty", "updated_at"])
    return balance


@transaction.atomic
def dispatch_fg(batch, warehouse, quantity, *, user=None, reference="", notes=""):
    """Physically remove reserved stock when a vehicle leaves."""
    quantity = Decimal(quantity)
    balance = _fg_balance_locked(batch, warehouse)
    if balance.reserved_qty < quantity:
        raise ValidationError({"quantity": f"Batch {batch.batch_number} has less reserved stock than this dispatch needs."})
    balance.quantity -= quantity
    balance.reserved_qty -= quantity
    balance.save(update_fields=["quantity", "reserved_qty", "updated_at"])
    StockMovement.objects.create(
        item_kind=StockMovement.ItemKind.FINISHED_GOODS, batch=batch, warehouse=warehouse,
        quantity=-quantity, movement_type=StockMovement.Type.DISPATCH,
        reference=reference or batch.batch_number, notes=notes, created_by=user,
    )
    return balance


@transaction.atomic
def return_fg(batch, warehouse, quantity, *, user=None, reference="", notes=""):
    """Goods that came back from a customer go back into stock."""
    return move_fg(batch, warehouse, Decimal(quantity), StockMovement.Type.RETURN_INWARD,
                   user=user, reference=reference, notes=notes)


@transaction.atomic
def transfer(*, item_kind, item, from_warehouse, to_warehouse, quantity, user=None, notes=""):
    """Move stock between two warehouses as a linked out/in pair."""
    if from_warehouse.pk == to_warehouse.pk:
        raise ValidationError({"to_warehouse": "Choose a different destination warehouse."})
    if Decimal(quantity) <= 0:
        raise ValidationError({"quantity": "Quantity must be greater than 0."})
    reference = f"TRF-{timezone.now():%Y%m%d%H%M%S%f}"
    if item_kind == StockMovement.ItemKind.RAW_MATERIAL:
        move_raw(item, from_warehouse, -Decimal(quantity), StockMovement.Type.TRANSFER_OUT,
                 user=user, reference=reference, notes=notes)
        move_raw(item, to_warehouse, Decimal(quantity), StockMovement.Type.TRANSFER_IN,
                 user=user, reference=reference, notes=notes)
    else:
        move_fg(item, from_warehouse, -Decimal(quantity), StockMovement.Type.TRANSFER_OUT,
                user=user, reference=reference, notes=notes)
        move_fg(item, to_warehouse, Decimal(quantity), StockMovement.Type.TRANSFER_IN,
                user=user, reference=reference, notes=notes)
    return reference


def available_batches(product, on_date=None):
    """
    Finished goods that can be sold for a product: completed batches, stock on hand,
    not expired. Ordered First-Expiry-First-Out.
    """
    today = on_date or timezone.localdate()
    return (
        FinishedGoodsStock.objects
        .filter(
            batch__product=product,
            batch__status="COMPLETED",
            batch__expiry_date__gte=today,
            quantity__gt=F("reserved_qty"),
        )
        .select_related("batch", "warehouse")
        .order_by("batch__expiry_date", "batch__manufacturing_date", "id")
    )


def allocate_fefo(product, quantity, on_date=None):
    """
    Split a requested quantity across batches, earliest expiry first.
    Returns [(balance, take_qty), ...]. Raises if there is not enough unexpired stock.
    Dispatch (Phase 4) uses this to pick batches.
    """
    remaining = Decimal(quantity)
    plan = []
    for balance in available_batches(product, on_date):
        if remaining <= 0:
            break
        take = min(balance.free_qty, remaining)
        plan.append((balance, take))
        remaining -= take
    if remaining > 0:
        raise ValidationError({"quantity": f"Only {Decimal(quantity) - remaining} {product.unit} available unexpired."})
    return plan
