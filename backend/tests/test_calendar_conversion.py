from contextlib import closing
import sqlite3

import jdatetime
import pytest
from sqlalchemy import create_engine

from app.convert_legacy_calendar import convert_legacy_calendar, jalali_date


@pytest.fixture
def legacy(tmp_path):
    path = tmp_path / "copy.db"
    with closing(sqlite3.connect(path)) as db:
        db.executescript("""
            PRAGMA foreign_keys=ON;
            CREATE TABLE products (id TEXT PRIMARY KEY, price INTEGER NOT NULL);
            CREATE TABLE product_batches (
                id INTEGER PRIMARY KEY, product_id TEXT REFERENCES products(id),
                production_date DATE, expiry_date DATE, batch_number TEXT,
                CHECK (expiry_date IS NULL OR expiry_date >= production_date)
            );
            CREATE INDEX ix_batch_product ON product_batches(product_id);
            INSERT INTO products VALUES ('a', 123), ('b', 456);
            INSERT INTO product_batches VALUES (1, 'a', '2024-03-20', '2025-03-20', 'G');
            INSERT INTO product_batches VALUES (2, 'b', '1403-02-31', NULL, 'J');
            INSERT INTO product_batches VALUES (3, 'a', NULL, NULL, 'N');
        """)
        db.commit()
    engine = create_engine(f"sqlite:///{path.as_posix()}")
    yield engine, path
    engine.dispose()


def test_conversion_preserves_days_ids_and_links_and_is_repeatable(legacy):
    engine, path = legacy
    result = convert_legacy_calendar(engine)
    assert result["products"] == 2 and result["batches"] == 3
    with closing(sqlite3.connect(result["backup"])) as backup:
        assert backup.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
        assert backup.execute("SELECT production_date FROM product_batches WHERE id=1").fetchone()[0] == "2024-03-20"
    with engine.connect() as db:
        assert db.exec_driver_sql("SELECT id, price, date_calendar FROM products ORDER BY id").all() == [
            ("a", 123, "JALALI"), ("b", 456, "JALALI")]
        rows = db.exec_driver_sql("SELECT id, product_id, production_date, expiry_date, batch_number FROM product_batches ORDER BY id").all()
        assert rows == [(1, "a", "1403-01-01", "1403-12-30", "G"),
                        (2, "b", "1403-02-31", None, "J"), (3, "a", None, None, "N")]
        assert jdatetime.date(1403, 1, 1).togregorian().isoformat() == "2024-03-20"
        assert jdatetime.date(1403, 12, 30).togregorian().isoformat() == "2025-03-20"
        assert db.exec_driver_sql("PRAGMA foreign_key_check").all() == []
        assert "ix_batch_product" in {r[1] for r in db.exec_driver_sql("PRAGMA index_list(product_batches)")}
    assert convert_legacy_calendar(engine)["already_applied"]
    assert len(list(path.parent.glob("*.bak"))) == 1


def test_failure_rolls_back_schema_and_data(legacy):
    engine, _ = legacy
    def fail():
        raise RuntimeError("injected failure")
    with pytest.raises(RuntimeError, match="injected"):
        convert_legacy_calendar(engine, after_updates=fail)
    with engine.connect() as db:
        assert "date_calendar" not in {r[1] for r in db.exec_driver_sql("PRAGMA table_info(products)")}
        assert db.exec_driver_sql("SELECT production_date FROM product_batches WHERE id=1").scalar_one() == "2024-03-20"
    assert not convert_legacy_calendar(engine)["already_applied"]


def test_backup_failure_stops_conversion(legacy, monkeypatch):
    engine, _ = legacy
    def fail(path):
        raise OSError("backup failed")
    monkeypatch.setattr("app.convert_legacy_calendar.backup_copy", fail)
    with pytest.raises(OSError):
        convert_legacy_calendar(engine)
    with engine.connect() as db:
        assert "date_calendar" not in {r[1] for r in db.exec_driver_sql("PRAGMA table_info(products)")}
        assert db.exec_driver_sql("SELECT production_date FROM product_batches WHERE id=1").scalar_one() == "2024-03-20"


def test_invalid_or_ambiguous_dates_stop():
    assert jalali_date(None) is None
    assert jalali_date("1403-02-31") == "1403-02-31"
    for value in ("2024-02-30", "1800-13-01", "not-a-date", 123, "1200-01-01"):
        with pytest.raises(ValueError):
            jalali_date(value)
