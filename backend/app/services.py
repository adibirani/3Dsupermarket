from datetime import date, datetime, timedelta, timezone

from fastapi import HTTPException
from sqlalchemy import delete, func, select, text
from sqlalchemy.orm import Session

from .models import Cart, CartItem, CartStockReservation, Placement, PlacementStock, Product, ProductBatch
from .calendars import add_calendar_months, detect_product_calendar, to_gregorian, validate_product_date_range


def lock_product_calendar(db: Session):
    # Serialize first-batch detection with calendar updates on SQLite.
    connection = db.connection()
    if connection.dialect.name == "sqlite" and not connection.connection.driver_connection.in_transaction:
        db.execute(text("BEGIN IMMEDIATE"))


def create_batch(db: Session, product_id: str, payload):
    lock_product_calendar(db)
    product = db.get(Product, product_id)
    if product is None:
        raise HTTPException(404, "Product not found")
    try:
        detected = detect_product_calendar(payload.production_date)
        has_batches = db.scalar(select(ProductBatch.id).where(ProductBatch.product_id == product_id).limit(1)) is not None
        calendar = product.date_calendar if has_batches else detected
        validate_product_date_range(payload.production_date, calendar)
        if payload.expiry_date:
            validate_product_date_range(payload.expiry_date, calendar)
        production = to_gregorian(payload.production_date, calendar)
        if payload.expiry_date and to_gregorian(payload.expiry_date, calendar) < production:
            raise ValueError("Expiry cannot precede production")
    except (ValueError, OverflowError) as error:
        raise HTTPException(422, str(error))
    expiry = payload.expiry_date
    source = "packaging" if expiry else None
    if expiry is None and product.shelf_life_months is not None:
        try:
            expiry = add_calendar_months(payload.production_date, product.shelf_life_months, calendar)
        except (ValueError, OverflowError):
            raise HTTPException(422, "Calculated expiry is outside the supported date range")
        source = "calculated"
    product.date_calendar = calendar
    row = ProductBatch(product_id=product_id, batch_number=payload.batch_number,
                       production_date=payload.production_date, expiry_date=expiry,
                       expiry_date_source=source)
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


def set_placement_stock(db: Session, placement_id: str, batch_id: int, quantity: int):
    from .placement_planning import managed_primary
    lock_product_calendar(db)
    expire_reservations_locked(db)
    placement = db.get(Placement, placement_id)
    batch = db.get(ProductBatch, batch_id)
    if placement is None or batch is None:
        raise HTTPException(404, "Placement or batch not found")
    if placement.product_id != batch.product_id:
        raise HTTPException(422, "Batch and placement must belong to the same product")
    primary = managed_primary(db, batch.product_id)
    if primary is not None and placement_id != primary:
        raise HTTPException(409, "Use the product's assigned stock position")
    reserved = db.scalar(select(func.sum(CartStockReservation.quantity)).where(
        CartStockReservation.placement_id == placement_id, CartStockReservation.batch_id == batch_id)) or 0
    if quantity < reserved:
        raise HTTPException(409, "Stock is below reserved quantity")
    row = db.scalar(select(PlacementStock).where(PlacementStock.placement_id == placement_id,
                                                PlacementStock.batch_id == batch_id))
    if row is None:
        row = PlacementStock(placement_id=placement_id, batch_id=batch_id, quantity=quantity)
        db.add(row)
    else:
        row.quantity = quantity
    db.commit()
    db.refresh(row)
    return row


def stock_plan(db: Session, product_id: str, quantity: int, today: date | None = None):
    product = db.get(Product, product_id)
    if product is None:
        raise HTTPException(404, "Product not found")
    today = today or date.today()
    rows = db.execute(select(PlacementStock, ProductBatch).join(ProductBatch, PlacementStock.batch_id == ProductBatch.id)
                      .join(Placement, PlacementStock.placement_id == Placement.id)
                      .where(Placement.product_id == product_id, ProductBatch.product_id == product_id,
                             PlacementStock.quantity > 0, ProductBatch.expiry_date.is_not(None))).all()
    rows = [(stock, batch) for stock, batch in rows
            if to_gregorian(batch.production_date, product.date_calendar) <= today
            <= to_gregorian(batch.expiry_date, product.date_calendar)]
    rows.sort(key=lambda pair: (to_gregorian(pair[1].expiry_date, product.date_calendar),
                                pair[1].id, pair[0].placement_id))
    remaining = quantity
    allocations = []
    for stock, batch in rows:
        take = min(remaining, stock.quantity)
        allocations.append({"placement_id": stock.placement_id, "batch_id": batch.id,
                            "batch_number": batch.batch_number, "expiry_date": batch.expiry_date,
                            "calendar_type": product.date_calendar, "date_calendar": product.date_calendar,
                            "quantity": take})
        remaining -= take
        if remaining == 0:
            break
    return {"product_id": product_id, "requested_quantity": quantity,
            "allocations": allocations, "unfilled_quantity": remaining}


def ensure_cart(db: Session, cart_id: str) -> Cart:
    cart = db.get(Cart, cart_id)
    if cart is None:
        cart = Cart(id=cart_id)
        db.add(cart)
        db.commit()
        db.refresh(cart)
    return cart


def cart_payload(db: Session, cart_id: str):
    cart = ensure_cart(db, cart_id)
    rows = db.scalars(select(CartItem).where(CartItem.cart_id == cart_id).order_by(CartItem.id)).all()
    items = []
    for row in rows:
        p = row.product
        subtotal = p.sale_price_minor * row.quantity
        items.append({"productId": p.id, "name": p.name, "brand": p.brand,
                      "imageUrl": p.image_url, "visualKey": p.visual_key,
                      "quantity": row.quantity, "unitPriceMinor": p.sale_price_minor,
                      "subtotalMinor": subtotal, "currency": p.currency})
    return {"cartId": cart.id, "items": items, "reservationExpired": cart.reservation_expired,
            "placementAvailability": placement_availability(db),
            "totalQuantity": sum(item["quantity"] for item in items),
            "totalMinor": sum(item["subtotalMinor"] for item in items),
            "currency": items[0]["currency"] if items else "IRR"}


def placement_availability(db: Session):
    rows = db.execute(select(PlacementStock.placement_id, func.sum(PlacementStock.quantity))
                      .group_by(PlacementStock.placement_id))
    totals = {key: int(count) for key, count in rows}
    reserved = db.execute(select(CartStockReservation.placement_id, func.sum(CartStockReservation.quantity))
                          .group_by(CartStockReservation.placement_id))
    for key, count in reserved:
        if key in totals:
            totals[key] = max(0, totals[key] - int(count))
    return totals


RESERVATION_TTL = timedelta(minutes=15)


def activity_time():
    # SQLite stores these timestamps as naive UTC.
    return datetime.now(timezone.utc).replace(tzinfo=None)


def expire_reservations_locked(db: Session, now=None):
    now = now or activity_time()
    expired_ids = select(Cart.id).where(Cart.reservation_expired.is_(False),
                                       Cart.last_activity_at.is_not(None),
                                       Cart.last_activity_at <= now - RESERVATION_TTL)
    db.execute(delete(CartStockReservation).where(CartStockReservation.cart_id.in_(expired_ids)))
    result = db.execute(Cart.__table__.update().where(Cart.id.in_(expired_ids)).values(reservation_expired=True))
    return result.rowcount


def cleanup_expired_reservations(db: Session, now=None):
    lock_product_calendar(db)
    count = expire_reservations_locked(db, now)
    db.commit()
    return count


def stock_allocations(db: Session, cart_id: str, product_id: str, target: int, placement_id=None):
    stocks = db.execute(select(PlacementStock, ProductBatch)
                        .join(ProductBatch, ProductBatch.id == PlacementStock.batch_id)
                        .join(Placement, Placement.id == PlacementStock.placement_id)
                        .where(ProductBatch.product_id == product_id, Placement.product_id == product_id)).all()
    taken = {}
    for place, batch, count in db.execute(select(CartStockReservation.placement_id, CartStockReservation.batch_id,
                                                 func.sum(CartStockReservation.quantity))
                                         .where(CartStockReservation.cart_id != cart_id,
                                                CartStockReservation.product_id == product_id)
                                         .group_by(CartStockReservation.placement_id, CartStockReservation.batch_id)):
        taken[(place, batch)] = int(count)
    allocations = []
    remaining = target
    stocks.sort(key=lambda pair: (pair[0].placement_id != placement_id, pair[1].id, pair[0].placement_id))
    for stock, batch in stocks:
        available = max(0, stock.quantity - taken.get((stock.placement_id, batch.id), 0))
        take = min(remaining, available)
        if take:
            allocations.append((stock.placement_id, batch.id, take))
            remaining -= take
        if remaining == 0:
            break
    return bool(stocks), allocations, remaining


def replace_reservations(db, cart_id, product_id, allocations):
    db.execute(delete(CartStockReservation).where(CartStockReservation.cart_id == cart_id,
                                                   CartStockReservation.product_id == product_id))
    for place, batch, count in allocations:
        db.add(CartStockReservation(cart_id=cart_id, product_id=product_id, placement_id=place,
                                    batch_id=batch, quantity=count))


def resume_cart_locked(db: Session, cart: Cart):
    """Reacquire only available stock after expiry, keeping the cart as a wish list."""
    adjustments = []
    if not cart.reservation_expired:
        return adjustments
    rows = db.scalars(select(CartItem).where(CartItem.cart_id == cart.id).order_by(CartItem.id)).all()
    for row in rows:
        tracked, allocations, remaining = stock_allocations(db, cart.id, row.product_id, row.quantity)
        if not tracked:
            continue
        actual = row.quantity - remaining
        replace_reservations(db, cart.id, row.product_id, allocations)
        if actual != row.quantity:
            adjustments.append({"productId": row.product_id, "requested": row.quantity, "quantity": actual})
            if actual:
                row.quantity = actual
            else:
                db.delete(row)
        db.flush()
    cart.reservation_expired = False
    return adjustments


def heartbeat_cart(db: Session, cart_id: str):
    lock_product_calendar(db)
    now = activity_time()
    expire_reservations_locked(db, now)
    cart = db.get(Cart, cart_id)
    if cart is None:
        cart = Cart(id=cart_id, reservation_expired=False)
        db.add(cart)
        db.flush()
    was_expired = cart.reservation_expired and db.scalar(
        select(CartItem.id).where(CartItem.cart_id == cart_id).limit(1)) is not None
    adjustments = resume_cart_locked(db, cart)
    cart.last_activity_at = now
    db.commit()
    result = cart_payload(db, cart_id)
    result.update(reservationResumed=was_expired, adjustedItems=adjustments)
    return result


def read_cart(db: Session, cart_id: str):
    lock_product_calendar(db)
    expire_reservations_locked(db)
    cart = db.get(Cart, cart_id)
    if cart is None:
        cart = Cart(id=cart_id, reservation_expired=False)
        db.add(cart)
    db.commit()
    return cart_payload(db, cart_id)


def set_cart_quantity(db: Session, cart_id: str, product_id: str, quantity: int,
                      *, increment: bool = False, placement_id: str | None = None):
    lock_product_calendar(db)  # Serialize stock allocation with other SQLite writers.
    now = activity_time()
    expire_reservations_locked(db, now)
    if db.get(Product, product_id) is None:
        raise HTTPException(404, "Product not found")
    cart = db.get(Cart, cart_id)
    if cart is None:
        if not increment:
            raise HTTPException(404, "Cart item not found")
        cart = Cart(id=cart_id)
        db.add(cart)
        db.flush()
    resume_cart_locked(db, cart)
    row = db.scalar(select(CartItem).where(CartItem.cart_id == cart_id, CartItem.product_id == product_id))
    if not increment and row is None:
        raise HTTPException(404, "Cart item not found")
    target = quantity + (row.quantity if increment and row else 0)
    if target > 999:
        raise HTTPException(422, "Cart quantity limit exceeded")
    if placement_id is not None:
        placement = db.get(Placement, placement_id)
        if placement is None or placement.product_id != product_id:
            raise HTTPException(422, "Invalid placement")
    tracked, allocations, remaining = stock_allocations(db, cart_id, product_id, target, placement_id)
    if tracked and remaining:
        raise HTTPException(409, "Insufficient stock")
    replace_reservations(db, cart_id, product_id, allocations)
    if target == 0:
        db.delete(row)
    elif row:
        row.quantity = target
    else:
        db.add(CartItem(cart_id=cart_id, product_id=product_id, quantity=target))
    cart.last_activity_at = now
    cart.updated_at = datetime.now(timezone.utc)
    db.commit()
    return cart_payload(db, cart_id)


def add_item(db: Session, cart_id: str, product_id: str, quantity: int, placement_id: str | None = None):
    return set_cart_quantity(db, cart_id, product_id, quantity, increment=True, placement_id=placement_id)
