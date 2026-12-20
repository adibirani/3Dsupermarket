import os
import asyncio
import logging
from contextlib import asynccontextmanager, suppress
from datetime import datetime, timezone
from pathlib import Path

from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .database import Base, engine, get_db
from .models import Cart, CartItem, Comment, Placement, PlacementStock, Product, ProductBatch
from .migrations import localize_demo, migrate, migrate_cart_activity, migrate_date_calendar, migrate_shelf_life_text
from .schemas import BatchCreate, BatchOut, CartAdd, CartQuantity, CommentCreate, CommentOut, PlacementAssignment, PlacementOut, ProductCreate, ProductOut, ProductUpdate, ShelfLifeUpdate, StockOut, StockSet, sync_shelf_life
from .placement_planning import CATEGORIES, assign_placement, category_key, placement_options, placement_preview
from .services import add_item, cleanup_expired_reservations, create_batch, heartbeat_cart, lock_product_calendar, read_cart, set_cart_quantity, set_placement_stock, stock_plan

logger = logging.getLogger(__name__)


def cleanup_cart_leases():
    with Session(engine) as db:
        return cleanup_expired_reservations(db)


@asynccontextmanager
async def lifespan(app):
    await asyncio.to_thread(cleanup_cart_leases)
    async def sweep():
        while True:
            await asyncio.sleep(60)
            try:
                await asyncio.to_thread(cleanup_cart_leases)
            except Exception:
                logger.exception("Cart reservation cleanup failed")
    task = asyncio.create_task(sweep())
    try:
        yield
    finally:
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task


def create_app():
    Path(__file__).resolve().parents[1].joinpath("data").mkdir(parents=True, exist_ok=True)
    migrate(engine)
    migrate_date_calendar(engine)
    migrate_cart_activity(engine)
    migrate_shelf_life_text(engine)
    localize_demo(engine)
    Base.metadata.create_all(bind=engine)
    app = FastAPI(title="Virtual Supermarket API", version="1.0.0", lifespan=lifespan)
    origins = [o.strip() for o in os.getenv("CORS_ORIGINS", "http://127.0.0.1:4173,http://localhost:4173").split(",") if o.strip()]
    app.add_middleware(CORSMiddleware, allow_origins=origins, allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"], allow_headers=["Content-Type", "X-Cart-Id"])

    @app.get("/api/v1/health")
    def health():
        return {"status": "ok"}

    @app.get("/api/v1/products", response_model=list[ProductOut])
    def products(db: Session = Depends(get_db)):
        return db.scalars(select(Product).order_by(Product.id)).all()

    @app.get("/api/v1/products/stock-summary", response_model=dict[str, int])
    def product_stock_summary(db: Session = Depends(get_db)):
        rows = db.execute(
            select(ProductBatch.product_id, func.sum(PlacementStock.quantity))
            .join(PlacementStock, PlacementStock.batch_id == ProductBatch.id)
            .join(Placement, Placement.id == PlacementStock.placement_id)
            .where(Placement.product_id == ProductBatch.product_id)
            .group_by(ProductBatch.product_id)
        )
        return {product_id: int(quantity) for product_id, quantity in rows}

    @app.post("/api/v1/products", response_model=ProductOut, status_code=201)
    def create_product(payload: ProductCreate, db: Session = Depends(get_db)):
        row = Product(**payload.model_dump())
        db.add(row)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            raise HTTPException(409, "Product ID, SKU or barcode already exists")
        db.refresh(row)
        return row

    @app.get("/api/v1/placement-categories")
    def placement_categories():
        return CATEGORIES

    @app.get("/api/v1/products/{product_id}/placement-options")
    def product_placement_options(product_id: str, category: str | None = None, db: Session = Depends(get_db)):
        return placement_options(db, product_id, category)

    @app.get("/api/v1/products/{product_id}/placement-preview")
    def product_placement_preview(product_id: str, group: str, category: str, db: Session = Depends(get_db)):
        return placement_preview(db, product_id, group, category)

    @app.post("/api/v1/products/{product_id}/placement")
    def assign_product_placement(product_id: str, payload: PlacementAssignment, db: Session = Depends(get_db)):
        return assign_placement(db, product_id, payload.group, payload.category)

    @app.patch("/api/v1/products/{product_id}/shelf-life", response_model=ProductOut)
    def update_shelf_life(product_id: str, payload: ShelfLifeUpdate, db: Session = Depends(get_db)):
        row = db.get(Product, product_id)
        if row is None: raise HTTPException(404, "Product not found")
        try:
            changes = sync_shelf_life(payload.model_dump(exclude_unset=True))
        except ValueError as error:
            raise HTTPException(422, str(error))
        for field, value in changes.items():
            setattr(row, field, value)
        db.commit()
        return row

    @app.patch("/api/v1/products/{product_id}", response_model=ProductOut)
    def update_product(product_id: str, payload: ProductUpdate, db: Session = Depends(get_db)):
        lock_product_calendar(db)
        row = db.get(Product, product_id)
        if row is None: raise HTTPException(404, "Product not found")
        changes = payload.model_dump(exclude_unset=True)
        if ("category" in changes and category_key(changes["category"]) != category_key(row.category)
                and not row.demo and db.scalar(select(Placement.id).where(Placement.product_id == product_id).limit(1))):
            raise HTTPException(409, "Cannot change category while product has a shelf position")
        try:
            sync_shelf_life(changes)
        except ValueError as error:
            raise HTTPException(422, str(error))
        for field in ("name", "brand", "description", "base_price_minor", "sale_price_minor"):
            if field in changes and changes[field] is None:
                raise HTTPException(422, field + " cannot be null")
        base_price = changes.get("base_price_minor", row.base_price_minor)
        sale_price = changes.get("sale_price_minor", row.sale_price_minor)
        if sale_price > base_price:
            raise HTTPException(422, "Sale price cannot exceed base price")
        if "date_calendar" in changes:
            calendar = changes["date_calendar"]
            if calendar is None:
                raise HTTPException(422, "date_calendar cannot be null")
            if calendar != row.date_calendar:
                existing = db.scalar(select(ProductBatch.id).where(ProductBatch.product_id == product_id).limit(1))
                if existing is not None:
                    raise HTTPException(409, "Cannot change calendar after batches have been recorded")
                row.date_calendar = calendar
        for field, value in changes.items():
            if field != "date_calendar":
                setattr(row, field, value)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            raise HTTPException(409, "Product barcode already exists")
        return row

    @app.post("/api/v1/products/{product_id}/batches", response_model=BatchOut, status_code=201)
    def post_batch(product_id: str, payload: BatchCreate, db: Session = Depends(get_db)):
        return create_batch(db, product_id, payload)

    @app.get("/api/v1/products/{product_id}/batches", response_model=list[BatchOut])
    def batches(product_id: str, db: Session = Depends(get_db)):
        if db.get(Product, product_id) is None: raise HTTPException(404, "Product not found")
        return db.scalars(select(ProductBatch).where(ProductBatch.product_id == product_id).order_by(ProductBatch.id)).all()

    @app.get("/api/v1/products/{product_id}", response_model=ProductOut)
    def product(product_id: str, db: Session = Depends(get_db)):
        p = db.get(Product, product_id)
        if not p: raise HTTPException(404, "Product not found")
        return p

    @app.get("/api/v1/store/placements", response_model=list[PlacementOut])
    def placements(db: Session = Depends(get_db)):
        return db.scalars(select(Placement).order_by(Placement.id)).all()

    @app.get("/api/v1/store/placements/{placement_id}/stock", response_model=list[StockOut])
    def placement_stock(placement_id: str, db: Session = Depends(get_db)):
        if db.get(Placement, placement_id) is None: raise HTTPException(404, "Placement not found")
        return db.scalars(select(PlacementStock).where(PlacementStock.placement_id == placement_id)).all()

    @app.put("/api/v1/store/placements/{placement_id}/stock/{batch_id}", response_model=StockOut)
    def put_stock(placement_id: str, batch_id: int, payload: StockSet, db: Session = Depends(get_db)):
        return set_placement_stock(db, placement_id, batch_id, payload.quantity)

    @app.get("/api/v1/products/{product_id}/stock-plan")
    def product_stock_plan(product_id: str, quantity: int = Query(default=1, ge=1, le=999), db: Session = Depends(get_db)):
        return stock_plan(db, product_id, quantity)

    @app.get("/api/v1/products/{product_id}/comments", response_model=list[CommentOut])
    def comments(product_id: str, db: Session = Depends(get_db)):
        if db.get(Product, product_id) is None: raise HTTPException(404, "Product not found")
        return db.scalars(select(Comment).where(Comment.product_id == product_id).order_by(Comment.id)).all()

    @app.post("/api/v1/products/{product_id}/comments", response_model=CommentOut, status_code=201)
    def create_comment(product_id: str, payload: CommentCreate, db: Session = Depends(get_db)):
        if db.get(Product, product_id) is None: raise HTTPException(404, "Product not found")
        text = payload.text.strip()
        if not text: raise HTTPException(422, "Comment cannot be blank")
        row = Comment(product_id=product_id, text=text, is_demo=False)
        db.add(row); db.commit(); db.refresh(row)
        return row

    def cart_header(x_cart_id: str | None):
        if not x_cart_id or len(x_cart_id) > 80 or not x_cart_id.replace("-", "").isalnum():
            raise HTTPException(400, "A valid X-Cart-Id header is required")
        return x_cart_id

    @app.get("/api/v1/cart")
    def get_cart(x_cart_id: str | None = Header(default=None), db: Session = Depends(get_db)):
        return read_cart(db, cart_header(x_cart_id))

    @app.post("/api/v1/cart/heartbeat")
    def cart_heartbeat(x_cart_id: str | None = Header(default=None), db: Session = Depends(get_db)):
        return heartbeat_cart(db, cart_header(x_cart_id))

    @app.post("/api/v1/cart/items")
    def post_cart_item(payload: CartAdd, x_cart_id: str | None = Header(default=None), db: Session = Depends(get_db)):
        return add_item(db, cart_header(x_cart_id), payload.productId, payload.quantity, payload.placementId)

    @app.patch("/api/v1/cart/items/{product_id}")
    def patch_cart_item(product_id: str, payload: CartQuantity, x_cart_id: str | None = Header(default=None), db: Session = Depends(get_db)):
        return set_cart_quantity(db, cart_header(x_cart_id), product_id, payload.quantity)

    @app.delete("/api/v1/cart/items/{product_id}")
    def delete_cart_item(product_id: str, x_cart_id: str | None = Header(default=None), db: Session = Depends(get_db)):
        return set_cart_quantity(db, cart_header(x_cart_id), product_id, 0)

    app.state.db_engine = engine
    return app


app = create_app()
