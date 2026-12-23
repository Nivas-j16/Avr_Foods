"""
Dispatch workflow.

  create (PENDING, stock reserved) -> ready (READY) -> dispatch (DISPATCHED, stock leaves)
    -> in transit -> delivered (DELIVERED) | failed (FAILED_DELIVERY) -> returned (RETURNED)
  pending or ready -> cancel (CANCELLED, reservation released)

Stock is reserved at creation so two dispatches cannot promise the same batch.
Order line progress and order status are recalculated after each change.
"""
from decimal import Decimal

from django.db import transaction
from django.db.models import Sum
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.customers.models import Customer, CustomerAddress
from apps.inventory import services as stock
from apps.orders.models import SalesOrder, SalesOrderItem
from apps.production.models import ProductionBatch

from .models import Dispatch, DispatchItem

Status = Dispatch.Status
ZERO = Decimal("0")
OPEN_ORDER_STATUSES = SalesOrder.OPEN


def _pending_on_order_item(order_item, exclude_dispatch=None):
    qs = DispatchItem.objects.filter(order_item=order_item, dispatch__status__in=Dispatch.RESERVING)
    if exclude_dispatch is not None:
        qs = qs.exclude(dispatch=exclude_dispatch)
    return qs.aggregate(t=Sum("quantity"))["t"] or ZERO


def _address_text(address, customer):
    if address is None:
        return customer.billing_address
    return f"{address.label}: {address.address}, {address.state} - {address.pin_code}"


def _default_address(customer):
    return customer.addresses.filter(is_default_delivery=True).first() or customer.addresses.first()


@transaction.atomic
def create_dispatch(*, customer, sales_order, delivery_address, dispatch_date, vehicle_number="",
                    driver_name="", driver_contact="", lines, user=None):
    """
    lines: [{product, quantity, order_item (optional), batch (optional)}].
    Without a batch, stock is allocated earliest-expiry-first. Stock is reserved immediately.
    """
    if sales_order is not None:
        if sales_order.status not in OPEN_ORDER_STATUSES:
            raise ValidationError({"sales_order": f"Order {sales_order.order_number} is {sales_order.get_status_display()}; it cannot be dispatched."})
        if sales_order.customer_id != customer.pk:
            raise ValidationError({"customer": "The order belongs to a different customer."})
    if not lines:
        raise ValidationError({"lines": "Add at least one product to dispatch."})

    # Resolve each line to an order line and check it against what is still to ship.
    resolved = []
    for line in lines:
        product = line["product"]
        qty = Decimal(line["quantity"])
        if qty <= 0:
            raise ValidationError({"lines": "Dispatch quantities must be greater than zero."})
        order_item = line.get("order_item")
        if sales_order is not None:
            if order_item is None:
                order_item = sales_order.items.filter(product=product).first()
                if order_item is None:
                    raise ValidationError({"lines": f"{product.sku} is not on order {sales_order.order_number}."})
            elif order_item.order_id != sales_order.pk or order_item.product_id != product.pk:
                raise ValidationError({"lines": "A dispatch line does not match the order."})
        else:
            order_item = None
        resolved.append({"product": product, "qty": qty, "order_item": order_item, "batch": line.get("batch")})

    per_item = {}
    for r in resolved:
        if r["order_item"] is not None:
            per_item[r["order_item"].pk] = per_item.get(r["order_item"].pk, ZERO) + r["qty"]
    for oi_pk, qty in per_item.items():
        oi = SalesOrderItem.objects.get(pk=oi_pk)
        remaining = oi.quantity - oi.qty_dispatched - _pending_on_order_item(oi)
        if qty > remaining:
            raise ValidationError({"lines": f"{oi.product.sku}: only {remaining} {oi.unit} is still to dispatch on the order."})

    address = delivery_address
    if address is None and sales_order is not None:
        address = sales_order.delivery_address
    if address is None:
        address = _default_address(customer)

    dispatch = Dispatch.objects.create(
        customer=customer, sales_order=sales_order, delivery_address=address,
        delivery_address_text=_address_text(address, customer), dispatch_date=dispatch_date,
        vehicle_number=vehicle_number, driver_name=driver_name, driver_contact=driver_contact,
        created_by=user,
    )

    # Allocate and reserve. Reserving each line before the next keeps FEFO allocation honest.
    for r in resolved:
        product, qty = r["product"], r["qty"]
        if r["batch"] is not None:
            batch = r["batch"]
            if batch.product_id != product.pk:
                raise ValidationError({"lines": f"Batch {batch.batch_number} is not {product.sku}."})
            if batch.status != ProductionBatch.Status.COMPLETED or batch.expiry_date < timezone.localdate():
                raise ValidationError({"lines": f"Batch {batch.batch_number} is not available for dispatch (expired or not completed)."})
            warehouse = stock.default_warehouse()
            stock.reserve_fg(batch, warehouse, qty)
            allocations = [(batch, warehouse, qty)]
        else:
            allocations = []
            for balance, take in stock.allocate_fefo(product, qty):
                stock.reserve_fg(balance.batch, balance.warehouse, take)
                allocations.append((balance.batch, balance.warehouse, take))
        for batch, warehouse, take in allocations:
            DispatchItem.objects.create(
                dispatch=dispatch, order_item=r["order_item"], product=product, batch=batch,
                warehouse=warehouse, quantity=take, unit=product.unit,
            )
    return dispatch


def _lock(dispatch_id, allowed, message):
    # of=("self",): PostgreSQL cannot lock the nullable sales order side of the join.
    dispatch = Dispatch.objects.select_for_update(of=("self",)).select_related("sales_order").get(pk=dispatch_id)
    if dispatch.status not in allowed:
        raise ValidationError({"status": message.format(status=dispatch.get_status_display())})
    return dispatch


def sync_order(order):
    """Recalculate order status from its lines and its dispatches."""
    if order is None:
        return
    lines = list(order.items.all())
    fully = all(l.qty_dispatched >= l.quantity for l in lines)
    some = any(l.qty_dispatched > 0 for l in lines)
    if not fully:
        if some and order.status in (SalesOrder.Status.DISPATCHED, SalesOrder.Status.DELIVERED):
            order.status = SalesOrder.Status.READY_FOR_DISPATCH
        elif some and order.status in OPEN_ORDER_STATUSES:
            order.status = SalesOrder.Status.READY_FOR_DISPATCH
        else:
            return
    else:
        on_road = Dispatch.objects.filter(sales_order=order, status__in=Dispatch.ON_ROAD).exists()
        order.status = SalesOrder.Status.DISPATCHED if on_road else SalesOrder.Status.DELIVERED
    order.save(update_fields=["status", "updated_at"])


@transaction.atomic
def mark_ready(dispatch_id, user=None):
    dispatch = _lock(dispatch_id, [Status.PENDING], "Only pending dispatches can be marked ready (current: {status}).")
    dispatch.status = Status.READY
    dispatch.save(update_fields=["status", "updated_at"])
    return dispatch


@transaction.atomic
def cancel_dispatch(dispatch_id, user=None):
    dispatch = _lock(dispatch_id, Dispatch.RESERVING, "Only pending or ready dispatches can be cancelled (current: {status}).")
    for item in dispatch.items.all():
        stock.release_fg(item.batch, item.warehouse, item.quantity)
    dispatch.status = Status.CANCELLED
    dispatch.save(update_fields=["status", "updated_at"])
    return dispatch


@transaction.atomic
def dispatch_now(dispatch_id, user=None):
    """The vehicle leaves: stock is removed from the warehouse and order lines are updated."""
    dispatch = _lock(dispatch_id, Dispatch.RESERVING, "Only pending or ready dispatches can leave the warehouse (current: {status}).")
    today = timezone.localdate()
    items = list(dispatch.items.select_related("batch", "order_item", "warehouse"))
    if not items:
        raise ValidationError({"items": "This dispatch has no stock lines."})
    for item in items:
        if item.batch.expiry_date < today:
            raise ValidationError({"items": f"Batch {item.batch.batch_number} has expired and cannot be dispatched."})
    for item in items:
        stock.dispatch_fg(item.batch, item.warehouse, item.quantity, user=user, reference=dispatch.dispatch_number,
                          notes=f"Dispatched to {dispatch.customer.company_name}")
        if item.order_item_id is not None:
            oi = SalesOrderItem.objects.select_for_update().get(pk=item.order_item_id)
            oi.qty_dispatched += item.quantity
            oi.save(update_fields=["qty_dispatched"])
    dispatch.status = Status.DISPATCHED
    dispatch.dispatched_at = timezone.now()
    dispatch.save(update_fields=["status", "dispatched_at", "updated_at"])
    sync_order(dispatch.sales_order)
    return dispatch


@transaction.atomic
def start_transit(dispatch_id, user=None):
    dispatch = _lock(dispatch_id, [Status.DISPATCHED], "Only dispatched vehicles can start transit (current: {status}).")
    dispatch.status = Status.IN_TRANSIT
    dispatch.save(update_fields=["status", "updated_at"])
    return dispatch


@transaction.atomic
def confirm_delivery(dispatch_id, user=None, *, received_by, notes=""):
    dispatch = _lock(dispatch_id, [Status.DISPATCHED, Status.IN_TRANSIT],
                     "Delivery can be confirmed only for goods on the road (current: {status}).")
    if not received_by.strip():
        raise ValidationError({"received_by": "Enter the name of the person who received the goods."})
    dispatch.status = Status.DELIVERED
    dispatch.received_by = received_by.strip()
    dispatch.delivery_notes = notes
    dispatch.delivered_at = timezone.now()
    dispatch.save()
    sync_order(dispatch.sales_order)
    return dispatch


@transaction.atomic
def fail_delivery(dispatch_id, user=None, *, reason):
    dispatch = _lock(dispatch_id, [Status.DISPATCHED, Status.IN_TRANSIT],
                     "Only goods on the road can be marked as a failed delivery (current: {status}).")
    if not reason.strip():
        raise ValidationError({"reason": "Give the reason the delivery failed."})
    dispatch.status = Status.FAILED_DELIVERY
    dispatch.failure_reason = reason.strip()
    dispatch.save()
    sync_order(dispatch.sales_order)
    return dispatch


@transaction.atomic
def mark_returned(dispatch_id, user=None, *, notes=""):
    """
    Goods come back from the customer. Unexpired goods return to the warehouse stock;
    expired goods are recorded as returned but not restocked.
    """
    dispatch = _lock(dispatch_id, [Status.FAILED_DELIVERY, Status.DELIVERED],
                     "Only failed or rejected deliveries can be returned (current: {status}).")
    today = timezone.localdate()
    for item in dispatch.items.select_related("batch", "order_item", "warehouse"):
        if item.batch.expiry_date >= today:
            stock.return_fg(item.batch, item.warehouse, item.quantity, user=user,
                            reference=dispatch.dispatch_number, notes=notes or "Customer return")
        if item.order_item_id is not None:
            oi = SalesOrderItem.objects.select_for_update().get(pk=item.order_item_id)
            oi.qty_dispatched = max(ZERO, oi.qty_dispatched - item.quantity)
            oi.save(update_fields=["qty_dispatched"])
    dispatch.status = Status.RETURNED
    dispatch.delivery_notes = notes or dispatch.delivery_notes
    dispatch.save()
    sync_order(dispatch.sales_order)
    return dispatch


def challan_data(dispatch):
    """Everything a printed delivery challan needs."""
    return {
        "challan_title": "Delivery Challan",
        "dispatch_number": dispatch.dispatch_number,
        "dispatch_date": dispatch.dispatch_date,
        "order_number": dispatch.sales_order.order_number if dispatch.sales_order else None,
        "customer": {
            "code": dispatch.customer.customer_code,
            "name": dispatch.customer.company_name,
            "gstin": dispatch.customer.gstin,
        },
        "delivery_address": dispatch.delivery_address_text,
        "vehicle_number": dispatch.vehicle_number,
        "driver_name": dispatch.driver_name,
        "driver_contact": dispatch.driver_contact,
        "lines": [
            {
                "product_sku": i.product.sku,
                "product_name": i.product.name,
                "batch_number": i.batch.batch_number,
                "expiry_date": i.batch.expiry_date,
                "quantity": str(i.quantity),
                "unit": i.unit,
            }
            for i in dispatch.items.select_related("product", "batch")
        ],
        "total_quantity": str(sum((i.quantity for i in dispatch.items.all()), ZERO)),
        "received_by": dispatch.received_by or None,
        "status": dispatch.status,
    }
