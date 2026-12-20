from datetime import date

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base
from app.models import Product
from app.migrations import migrate
from app.schemas import BatchCreate, ProductCreate
from app.services import create_batch


@pytest.fixture()
def db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with sessionmaker(bind=engine, expire_on_commit=False)() as session:
        yield session
    engine.dispose()


def product_data(**changes):
    return dict(id="test", sku="sku-test", barcode="123456", name="Test", brand="Test",
                description="Test", base_price_minor=1000, sale_price_minor=800,
                visual_key="test", **changes)


def test_batch_dates_are_snapshots(db):
    product = Product(**ProductCreate(**product_data(shelf_life_months=24, date_calendar="GREGORIAN")).model_dump())
    db.add(product)
    db.commit()
    first = create_batch(db, product.id, BatchCreate(production_date=date(2024, 2, 29)))
    assert first.expiry_date == "2026-02-28"
    assert first.expiry_date_source == "calculated"
    product.shelf_life_months = 12
    db.commit()
    second = create_batch(db, product.id, BatchCreate(production_date=date(2025, 1, 1), expiry_date=date(2027, 1, 1)))
    db.refresh(first)
    assert first.expiry_date == "2026-02-28"
    assert second.expiry_date == "2027-01-01" and second.expiry_date_source == "packaging"
    product.shelf_life_months = None
    db.commit()
    third = create_batch(db, product.id, BatchCreate(production_date=date(2025, 2, 1)))
    assert third.expiry_date is None and third.expiry_date_source is None
    assert len(product.batches) == 3


def test_invalid_dates_and_life():
    with pytest.raises(ValueError):
        BatchCreate(production_date=date(2025, 2, 1), expiry_date=date(2025, 1, 1))
    with pytest.raises(ValueError):
        ProductCreate(**product_data(shelf_life_months=0))


def test_legacy_migration_preserves_rows_and_is_repeatable(tmp_path):
    path = tmp_path / "legacy.db"
    engine = create_engine(f"sqlite:///{path.as_posix()}")
    with engine.begin() as connection:
        connection.exec_driver_sql("CREATE TABLE products (id TEXT PRIMARY KEY, name TEXT)")
        connection.exec_driver_sql("INSERT INTO products VALUES ('old', 'Existing')")
    migrate(engine)
    migrate(engine)
    with engine.connect() as connection:
        assert connection.exec_driver_sql("SELECT name, barcode, shelf_life_months FROM products").one() == ("Existing", None, None)
    assert len(list(tmp_path.glob("*.bak"))) == 1
    engine.dispose()


