"""Additive SQLite migration for installations predating product batches."""
from datetime import datetime, timezone
from pathlib import Path
import sqlite3
from uuid import uuid4

from sqlalchemy import inspect, text


def migrate_shelf_life_text(engine):
    if engine.dialect.name != "sqlite" or not inspect(engine).has_table("products"):
        return
    columns = {column["name"] for column in inspect(engine).get_columns("products")}
    if "shelf_life_text" in columns:
        return
    database = engine.url.database
    if database and database != ":memory:":
        path = Path(database)
        destination = path.with_name(path.name + ".pre-shelf-text-" + uuid4().hex + ".bak")
        with destination.open("xb"):
            pass
        with sqlite3.connect(path) as source, sqlite3.connect(destination) as backup:
            source.backup(backup)
            if backup.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                raise RuntimeError("Shelf-life backup failed integrity check")
    with engine.connect() as connection:
        connection.exec_driver_sql("BEGIN IMMEDIATE")
        try:
            connection.exec_driver_sql("ALTER TABLE products ADD COLUMN shelf_life_text VARCHAR(120)")
            if "shelf_life_months" in columns:
                connection.exec_driver_sql("UPDATE products SET shelf_life_text = CAST(shelf_life_months AS TEXT) || ' ماه' WHERE shelf_life_months IS NOT NULL")
            connection.commit()
        except Exception:
            connection.rollback()
            raise


def migrate_cart_activity(engine):
    """Add the cart lease fields after verifying a SQLite backup."""
    if engine.dialect.name != "sqlite" or not inspect(engine).has_table("carts"):
        return
    columns = {column["name"] for column in inspect(engine).get_columns("carts")}
    if {"last_activity_at", "reservation_expired"} <= columns:
        return
    database = engine.url.database
    if database and database != ":memory:":
        path = Path(database)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
        destination = path.with_name(path.name + ".pre-cart-activity-" + stamp + "-" + uuid4().hex + ".bak")
        with destination.open("xb"):
            pass
        with sqlite3.connect(path) as source, sqlite3.connect(destination) as backup:
            source.backup(backup)
            if backup.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                raise RuntimeError("Cart migration backup failed integrity check")
    with engine.connect() as connection:
        connection.exec_driver_sql("BEGIN IMMEDIATE")
        try:
            if "last_activity_at" not in columns:
                connection.exec_driver_sql("ALTER TABLE carts ADD COLUMN last_activity_at DATETIME")
            if "reservation_expired" not in columns:
                connection.exec_driver_sql("ALTER TABLE carts ADD COLUMN reservation_expired BOOLEAN NOT NULL DEFAULT 0")
            connection.execute(text("UPDATE carts SET last_activity_at = :now WHERE last_activity_at IS NULL AND reservation_expired = 0"),
                               {"now": datetime.now(timezone.utc).replace(tzinfo=None).isoformat(" ")})
            connection.commit()
        except Exception:
            connection.rollback()
            raise


def backup_database(engine, label):
    database = engine.url.database
    if database and database != ":memory:":
        path = Path(database)
        if path.exists():
            stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
            with sqlite3.connect(path) as source, sqlite3.connect(path.with_name(path.name + ".pre-" + label + "-" + stamp + ".bak")) as backup:
                source.backup(backup)


def migrate(engine):
    inspector = inspect(engine)
    if engine.dialect.name != "sqlite" or not inspector.has_table("products"):
        return
    columns = {column["name"] for column in inspector.get_columns("products")}
    if {"barcode", "shelf_life_months"} <= columns:
        return
    backup_database(engine, "batches")
    with engine.begin() as connection:
        if "barcode" not in columns:
            connection.exec_driver_sql("ALTER TABLE products ADD COLUMN barcode VARCHAR(100)")
        if "shelf_life_months" not in columns:
            connection.exec_driver_sql("ALTER TABLE products ADD COLUMN shelf_life_months INTEGER CHECK (shelf_life_months > 0)")
        connection.exec_driver_sql("CREATE UNIQUE INDEX IF NOT EXISTS ux_products_barcode ON products (barcode)")


def migrate_date_calendar(engine):
    if engine.dialect.name != "sqlite":
        return
    inspector = inspect(engine)
    if not inspector.has_table("products"):
        return
    columns = {column["name"] for column in inspector.get_columns("products")}
    if "date_calendar" in columns:
        return
    raise RuntimeError("Run the explicit legacy calendar conversion on a database copy first: "
                       "python -m app.convert_legacy_calendar --database PATH --apply")


def localize_demo(engine):
    if engine.dialect.name != "sqlite" or not inspect(engine).has_table("products"):
        return
    names = {"OATS":"جو دوسر", "PASTA":"پاستا", "RICE":"برنج", "COFFEE":"قهوه",
             "TEA":"چای", "CEREAL":"غلات صبحانه", "BEANS":"لوبیا", "MILK":"شیر"}
    with engine.connect() as connection:
        rows = connection.execute(text("SELECT id, name FROM products WHERE demo = 1 AND sku LIKE 'DEMO-%' AND currency = 'USD'" )).all()
    if not rows:
        return
    backup_database(engine, "persian")
    with engine.begin() as connection:
        for row in rows:
            connection.execute(text("UPDATE products SET name=:name, brand='هرروز', currency='IRR', "
                                    "base_price_minor=base_price_minor*10000, sale_price_minor=sale_price_minor*10000, "
                                    "description='محصول نمایشی؛ مشخصات تجاری تأیید نشده است. قیمت نمونه بر حسب ریال.' WHERE id=:id"),
                               {"id": row.id, "name": names.get(row.name, row.name)})
