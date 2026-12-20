from datetime import date

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base
from app.models import Placement, Product, ProductBatch
from app.services import set_placement_stock, stock_plan


def test_stock_is_linked_to_product_and_planned_by_expiry():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with sessionmaker(bind=engine, expire_on_commit=False)() as db:
        for key in ("p", "other"):
            db.add(Product(id=key, sku=key, name=key, brand="test", description="test",
                           base_price_minor=10, sale_price_minor=10, visual_key=key, date_calendar="GREGORIAN"))
        db.flush()
        for key, product in (("a", "p"), ("b", "p"), ("c", "other")):
            db.add(Placement(id=key, product_id=product, shelf_id="s", position_x=0,
                             position_y=0, position_z=0, side=1, visual_key=key,
                             visual_variant=0, kind=0, label_group=key))
        batches = [ProductBatch(product_id="p", production_date="2024-01-01",
                                expiry_date=expiry.isoformat() if expiry else None, expiry_date_source="packaging" if expiry else None)
                   for expiry in (date(2026, 1, 1), date(2027, 1, 1), date(2024, 12, 31), None)]
        db.add_all(batches)
        db.commit()
        for batch in batches:
            set_placement_stock(db, "a", batch.id, 2)
        set_placement_stock(db, "b", batches[1].id, 3)
        with pytest.raises(HTTPException) as error:
            set_placement_stock(db, "c", batches[0].id, 1)
        assert error.value.status_code == 422
        plan = stock_plan(db, "p", 6, today=date(2026, 1, 1))
        assert [a["batch_id"] for a in plan["allocations"]] == [batches[0].id, batches[1].id, batches[1].id]
        assert [a["quantity"] for a in plan["allocations"]] == [2, 2, 2]
        assert plan["unfilled_quantity"] == 0
        assert stock_plan(db, "p", 10, today=date(2026, 1, 1))["unfilled_quantity"] == 3
    engine.dispose()
