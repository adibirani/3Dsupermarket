from datetime import datetime, timezone

from sqlalchemy import Boolean, CheckConstraint, Date, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint, event
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


def now_utc():
    return datetime.now(timezone.utc)


class Product(Base):
    __tablename__ = "products"
    __table_args__ = (CheckConstraint("shelf_life_months > 0"),
                      CheckConstraint("date_calendar IN ('JALALI', 'GREGORIAN')"),
                      CheckConstraint("base_price_minor >= 0 AND sale_price_minor >= 0 AND sale_price_minor <= base_price_minor"))
    id: Mapped[str] = mapped_column(String(80), primary_key=True)
    sku: Mapped[str] = mapped_column(String(100), unique=True, index=True)
    barcode: Mapped[str | None] = mapped_column(String(100), unique=True, nullable=True)
    shelf_life_months: Mapped[int | None] = mapped_column(Integer, nullable=True)
    shelf_life_text: Mapped[str | None] = mapped_column(String(120), nullable=True)
    date_calendar: Mapped[str] = mapped_column(String(10), default="JALALI", server_default="JALALI")
    name: Mapped[str] = mapped_column(String(120))
    brand: Mapped[str] = mapped_column(String(120))
    category: Mapped[str | None] = mapped_column(String(120), nullable=True)
    description: Mapped[str] = mapped_column(Text)
    weight_or_volume: Mapped[str | None] = mapped_column(String(80), nullable=True)
    base_price_minor: Mapped[int] = mapped_column(Integer)
    sale_price_minor: Mapped[int] = mapped_column(Integer)
    _discount_percent: Mapped[int] = mapped_column("discount_percent", Integer, default=0)
    currency: Mapped[str] = mapped_column(String(3), default="IRR")
    visual_key: Mapped[str] = mapped_column(String(80))
    image_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    demo: Mapped[bool] = mapped_column(Boolean, default=True)
    placements: Mapped[list["Placement"]] = relationship(back_populates="product")
    comments: Mapped[list["Comment"]] = relationship(back_populates="product", cascade="all, delete-orphan")
    batches: Mapped[list["ProductBatch"]] = relationship(back_populates="product")

    @property
    def calendar_type(self) -> str:
        """Compatibility name for earlier API clients."""
        return self.date_calendar

    @property
    def discount_percent(self) -> int:
        if not self.base_price_minor or self.sale_price_minor is None:
            return 0
        return max(0, round((self.base_price_minor - self.sale_price_minor) * 100 / self.base_price_minor))

    @discount_percent.setter
    def discount_percent(self, value: int):
        self._discount_percent = value


class ProductBatch(Base):
    __tablename__ = "product_batches"
    __table_args__ = (CheckConstraint("expiry_date IS NULL OR expiry_date >= production_date"),
                      CheckConstraint("(expiry_date IS NULL AND expiry_date_source IS NULL) OR (expiry_date IS NOT NULL AND expiry_date_source IN ('packaging', 'calculated'))"))
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    product_id: Mapped[str] = mapped_column(ForeignKey("products.id"), index=True)
    batch_number: Mapped[str | None] = mapped_column(String(100), nullable=True)
    production_date: Mapped[str] = mapped_column(String(10))
    expiry_date: Mapped[str | None] = mapped_column(String(10), nullable=True)
    expiry_date_source: Mapped[str | None] = mapped_column(String(20), nullable=True)
    product: Mapped[Product] = relationship(back_populates="batches")
    stocks: Mapped[list["PlacementStock"]] = relationship(back_populates="batch")


class Placement(Base):
    __tablename__ = "placements"
    id: Mapped[str] = mapped_column(String(100), primary_key=True)
    product_id: Mapped[str] = mapped_column(ForeignKey("products.id"), index=True)
    shelf_id: Mapped[str] = mapped_column(String(80), index=True)
    position_x: Mapped[float]
    position_y: Mapped[float]
    position_z: Mapped[float]
    side: Mapped[int] = mapped_column(Integer)
    visual_key: Mapped[str] = mapped_column(String(80))
    visual_variant: Mapped[int] = mapped_column(Integer)
    kind: Mapped[int] = mapped_column(Integer)
    label_group: Mapped[str] = mapped_column(String(100), index=True)
    product: Mapped[Product] = relationship(back_populates="placements")
    stocks: Mapped[list["PlacementStock"]] = relationship(back_populates="placement")


class PlacementStock(Base):
    __tablename__ = "placement_stock"
    __table_args__ = (UniqueConstraint("placement_id", "batch_id", name="uq_placement_batch"),
                      CheckConstraint("quantity >= 0"))
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    placement_id: Mapped[str] = mapped_column(ForeignKey("placements.id"), index=True)
    batch_id: Mapped[int] = mapped_column(ForeignKey("product_batches.id"), index=True)
    quantity: Mapped[int] = mapped_column(Integer)
    placement: Mapped[Placement] = relationship(back_populates="stocks")
    batch: Mapped[ProductBatch] = relationship(back_populates="stocks")


class Comment(Base):
    __tablename__ = "comments"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    product_id: Mapped[str] = mapped_column(ForeignKey("products.id"), index=True)
    text: Mapped[str] = mapped_column(String(300))
    author_label: Mapped[str | None] = mapped_column(String(80), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)
    product: Mapped[Product] = relationship(back_populates="comments")


class Cart(Base):
    __tablename__ = "carts"
    id: Mapped[str] = mapped_column(String(80), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc, onupdate=now_utc)
    last_activity_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    reservation_expired: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    items: Mapped[list["CartItem"]] = relationship(back_populates="cart", cascade="all, delete-orphan")


class CartItem(Base):
    __tablename__ = "cart_items"
    __table_args__ = (UniqueConstraint("cart_id", "product_id", name="uq_cart_product"),
                      CheckConstraint("quantity >= 1 AND quantity <= 999"))
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    cart_id: Mapped[str] = mapped_column(ForeignKey("carts.id"), index=True)
    product_id: Mapped[str] = mapped_column(ForeignKey("products.id"), index=True)
    quantity: Mapped[int] = mapped_column(Integer)
    cart: Mapped[Cart] = relationship(back_populates="items")
    product: Mapped[Product] = relationship()


class CartStockReservation(Base):
    __tablename__ = "cart_stock_reservations"
    cart_id: Mapped[str] = mapped_column(ForeignKey("carts.id"), primary_key=True)
    product_id: Mapped[str] = mapped_column(ForeignKey("products.id"), primary_key=True)
    placement_id: Mapped[str] = mapped_column(ForeignKey("placements.id"), primary_key=True)
    batch_id: Mapped[int] = mapped_column(ForeignKey("product_batches.id"), primary_key=True)
    quantity: Mapped[int] = mapped_column(Integer)


@event.listens_for(Product, "before_insert")
@event.listens_for(Product, "before_update")
def sync_legacy_discount(mapper, connection, product):
    product._discount_percent = product.discount_percent
