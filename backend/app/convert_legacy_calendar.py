"""Explicit, one-time conversion of a SQLite copy to Jalali batch dates."""
import argparse
from contextlib import closing
from datetime import date
from pathlib import Path
import re
import sqlite3
import tempfile

import jdatetime
from sqlalchemy import create_engine, text

MIGRATION = "legacy_batches_to_jalali_v1"


def jalali_date(value):
    if value is None:
        return None
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        raise ValueError(f"Unsupported stored date format: {value!r}")
    year, month, day = map(int, value.split("-"))
    if 1300 <= year <= 1699:
        jdatetime.date(year, month, day)
        return value
    if year >= 1700:
        original = date(year, month, day)
        converted = jdatetime.date.fromgregorian(date=original)
        if converted.togregorian() != original:
            raise ValueError("Calendar round-trip failed")
        return f"{converted.year:04d}-{converted.month:02d}-{converted.day:02d}"
    raise ValueError(f"Ambiguous stored date: {value!r}")


def backup_copy(path: Path) -> Path:
    # mkstemp creates a new file exclusively, including on Windows.
    import os
    fd, name = tempfile.mkstemp(prefix=path.name + ".pre-jalali-", suffix=".bak", dir=path.parent)
    os.close(fd)
    target = Path(name)
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as source, closing(sqlite3.connect(target)) as backup:
        source.backup(backup)
        if backup.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
            raise ValueError(f"Backup integrity check failed: {target}")
    return target


def convert_legacy_calendar(engine, *, after_updates=None):
    if engine.dialect.name != "sqlite" or not engine.url.database or engine.url.database == ":memory:":
        raise ValueError("A file-backed SQLite copy is required")
    path = Path(engine.url.database).resolve(strict=True)
    with engine.connect() as connection:
        connection.exec_driver_sql("BEGIN IMMEDIATE")
        try:
            tables = set(connection.exec_driver_sql("SELECT name FROM sqlite_master WHERE type='table'").scalars())
            if "products" not in tables:
                raise ValueError("Expected products table")
            triggers = connection.exec_driver_sql(
                "SELECT name FROM sqlite_master WHERE type='trigger' AND tbl_name IN ('products', 'product_batches')"
            ).scalars().all()
            if triggers:
                raise ValueError("Review product and batch triggers before conversion")
            if "calendar_conversion_history" in tables and connection.execute(
                text("SELECT 1 FROM calendar_conversion_history WHERE name=:name"), {"name": MIGRATION}
            ).first():
                connection.rollback()
                return {"already_applied": True, "backup": None}

            columns = {row[1] for row in connection.exec_driver_sql("PRAGMA table_info(products)")}
            products = connection.exec_driver_sql("SELECT id FROM products ORDER BY id").scalars().all()
            batches = connection.exec_driver_sql(
                "SELECT id, product_id, production_date, expiry_date, typeof(production_date), typeof(expiry_date) "
                "FROM product_batches ORDER BY id"
            ).all() if "product_batches" in tables else []
            converted = []
            product_ids = set(products)
            for batch_id, product_id, production, expiry, production_type, expiry_type in batches:
                if product_id not in product_ids:
                    raise ValueError(f"Batch {batch_id} has no associated product")
                if production_type not in ("text", "null") or expiry_type not in ("text", "null"):
                    raise ValueError(f"Batch {batch_id} has unsupported SQLite date storage")
                new_production, new_expiry = jalali_date(production), jalali_date(expiry)
                if new_production and new_expiry and new_expiry < new_production:
                    raise ValueError(f"Batch {batch_id} expires before production")
                if (new_production, new_expiry) != (production, expiry):
                    converted.append((batch_id, new_production, new_expiry))

            backup = backup_copy(path)
            if "date_calendar" not in columns:
                connection.exec_driver_sql(
                    "ALTER TABLE products ADD COLUMN date_calendar VARCHAR(10) NOT NULL "
                    "DEFAULT 'JALALI' CHECK (date_calendar IN ('JALALI', 'GREGORIAN'))"
                )
            for batch_id, production, expiry in converted:
                connection.execute(text(
                    "UPDATE product_batches SET production_date=:production, expiry_date=:expiry WHERE id=:id"
                ), {"id": batch_id, "production": production, "expiry": expiry})
            connection.exec_driver_sql("UPDATE products SET date_calendar='JALALI' WHERE date_calendar IS NOT 'JALALI'")
            if after_updates:
                after_updates()
            connection.exec_driver_sql("CREATE TABLE IF NOT EXISTS calendar_conversion_history (name TEXT PRIMARY KEY)")
            connection.execute(text("INSERT INTO calendar_conversion_history (name) VALUES (:name)"), {"name": MIGRATION})
            if connection.exec_driver_sql("PRAGMA integrity_check").scalars().all() != ["ok"]:
                raise ValueError("Database integrity check failed")
            if connection.exec_driver_sql("PRAGMA foreign_key_check").first() is not None:
                raise ValueError("Foreign key check failed")
            connection.commit()
            return {"already_applied": False, "backup": str(backup), "products": len(products), "batches": len(batches)}
        except BaseException:
            connection.rollback()
            raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", required=True, type=Path, help="Path to an independent SQLite copy")
    parser.add_argument("--apply", action="store_true", help="Confirm conversion of the specified copy")
    args = parser.parse_args()
    if not args.apply:
        parser.error("--apply is required")
    path = args.database.resolve(strict=True)
    default_database = Path(__file__).resolve().parents[1] / "data" / "store.db"
    if path == default_database.resolve():
        parser.error("The project database is excluded. Use an independent copy.")
    engine = create_engine("sqlite:///" + path.as_posix())
    try:
        print(convert_legacy_calendar(engine))
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
