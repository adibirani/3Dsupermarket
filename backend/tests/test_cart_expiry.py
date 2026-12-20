from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
import sqlite3
from threading import Barrier

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker

from app.database import Base
from app.migrations import migrate_cart_activity
from app.models import Cart, CartStockReservation, Placement, PlacementStock, Product, ProductBatch
from app import services


@pytest.fixture
def store(tmp_path, monkeypatch):
    engine = create_engine(f"sqlite:///{(tmp_path / 'leases.db').as_posix()}",
                           connect_args={"check_same_thread": False, "timeout": 15})
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    with Session.begin() as db:
        db.add(Product(id="p", sku="p", name="جو دوسر", brand="", description="",
                       base_price_minor=10, sale_price_minor=10, visual_key="p"))
        db.flush()
        db.add(Placement(id="s", product_id="p", shelf_id="s", position_x=0, position_y=0,
                         position_z=0, side=1, visual_key="p", visual_variant=0, kind=0, label_group="s"))
        db.add(ProductBatch(id=1, product_id="p", production_date="1403-01-01"))
        db.flush()
        db.add(PlacementStock(placement_id="s", batch_id=1, quantity=12))
    clock = [datetime(2026, 12, 18, 12)]
    monkeypatch.setattr(services, "activity_time", lambda: clock[0])
    yield engine, Session, clock
    engine.dispose()


def test_heartbeat_before_deadline_renews_and_silent_cart_expires(store):
    _, Session, clock = store
    with Session() as db:
        services.add_item(db, "a", "p", 12)
        clock[0] += timedelta(minutes=14, seconds=59)
        assert not services.heartbeat_cart(db, "a")["reservationResumed"]
        clock[0] += timedelta(minutes=14, seconds=59)
        assert services.cleanup_expired_reservations(db) == 0
        assert services.placement_availability(db)["s"] == 0
        clock[0] += timedelta(seconds=1)
        assert services.cleanup_expired_reservations(db) == 1
        assert services.cleanup_expired_reservations(db) == 0
        assert services.placement_availability(db)["s"] == 12
        assert services.read_cart(db, "a")["reservationExpired"]


@pytest.mark.parametrize("interruption", ["page closed", "network disconnected"])
def test_missing_heartbeats_release_without_browser_signal(store, interruption):
    _, Session, clock = store
    with Session() as db:
        services.add_item(db, "a", "p", 4)
        clock[0] += timedelta(minutes=15)
        assert services.cleanup_expired_reservations(db) == 1
        assert services.placement_availability(db)["s"] == 12


def test_stock_cannot_be_reduced_below_active_reservations(store):
    _, Session, _ = store
    with Session() as db:
        services.add_item(db, "a", "p", 8)
        with pytest.raises(HTTPException) as error:
            services.set_placement_stock(db, "s", 1, 7)
        assert error.value.status_code == 409
        db.rollback()
        assert services.placement_availability(db)["s"] == 4


def test_return_after_expiry_reacquires_only_free_stock(store):
    _, Session, clock = store
    with Session() as db:
        services.add_item(db, "a", "p", 12)
        clock[0] += timedelta(minutes=15)
        services.add_item(db, "b", "p", 9)
        result = services.heartbeat_cart(db, "a")
        assert result["reservationResumed"]
        assert result["items"][0]["quantity"] == 3
        assert result["adjustedItems"] == [{"productId": "p", "requested": 12, "quantity": 3}]
        assert result["placementAvailability"]["s"] == 0
        assert not services.heartbeat_cart(db, "a")["reservationResumed"]


def test_return_with_no_stock_removes_unavailable_item(store):
    _, Session, clock = store
    with Session() as db:
        services.add_item(db, "a", "p", 12)
        clock[0] += timedelta(minutes=16)
        services.add_item(db, "b", "p", 12)
        result = services.heartbeat_cart(db, "a")
        assert result["items"] == [] and result["adjustedItems"][0]["quantity"] == 0


def test_concurrent_reservations_and_release(store):
    _, Session, _ = store
    barrier = Barrier(2)
    def reserve(cart):
        with Session() as db:
            barrier.wait()
            try:
                services.add_item(db, cart, "p", 12)
                return cart
            except HTTPException as error:
                assert error.status_code == 409
                db.rollback()
                return None
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(reserve, ("a", "b")))
    winner = next(cart for cart in results if cart)
    assert results.count(None) == 1
    with Session() as db:
        assert db.scalar(select(func.sum(CartStockReservation.quantity))) == 12
        assert services.set_cart_quantity(db, winner, "p", 5)["placementAvailability"]["s"] == 7
        assert services.set_cart_quantity(db, winner, "p", 0)["placementAvailability"]["s"] == 12


def test_cleanup_after_restart(store):
    engine, Session, clock = store
    with Session() as db:
        services.add_item(db, "a", "p", 12)
    url = engine.url
    engine.dispose()
    clock[0] += timedelta(minutes=16)
    reopened = create_engine(url)
    try:
        with sessionmaker(bind=reopened)() as db:
            assert services.cleanup_expired_reservations(db) == 1
            assert services.placement_availability(db)["s"] == 12
    finally:
        reopened.dispose()


def test_cart_migration_backup_and_repeat(tmp_path):
    path = tmp_path / "old.db"
    with sqlite3.connect(path) as db:
        db.execute("CREATE TABLE carts (id TEXT PRIMARY KEY, created_at DATETIME, updated_at DATETIME)")
        db.execute("INSERT INTO carts(id) VALUES ('old')")
    engine = create_engine(f"sqlite:///{path.as_posix()}")
    try:
        migrate_cart_activity(engine)
        migrate_cart_activity(engine)
        backups = list(tmp_path.glob("*.bak"))
        assert len(backups) == 1
        with sqlite3.connect(backups[0]) as backup:
            assert backup.execute("PRAGMA integrity_check").fetchone() == ("ok",)
            assert backup.execute("SELECT id FROM carts").fetchone() == ("old",)
            assert "last_activity_at" not in {r[1] for r in backup.execute("PRAGMA table_info(carts)")}
        with engine.connect() as db:
            row = db.exec_driver_sql("SELECT last_activity_at, reservation_expired FROM carts WHERE id='old'").one()
            assert row[0] is not None and row[1] == 0
    finally:
        engine.dispose()
