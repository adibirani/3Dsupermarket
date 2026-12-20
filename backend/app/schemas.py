from datetime import date, datetime
from typing import Literal
from uuid import uuid4
import re
from pydantic import AliasChoices, BaseModel, ConfigDict, Field, field_validator, model_validator

DateCalendar = Literal["JALALI", "GREGORIAN"]


def normalize_persian_yeh(value):
    return value.replace("ي", "ی") if isinstance(value, str) else value


def shelf_life_in_months(value):
    if not value:
        return None
    digits = value.translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")).strip()
    match = re.fullmatch(r"([0-9]+)\s*(?:ماه)?", digits)
    if not match:
        return None
    months = int(match[1])
    return months if 0 < months <= 9223372036854775807 else None


def sync_shelf_life(values):
    """Keep the text and optional calendar-month calculation in agreement."""
    if "shelf_life_text" in values:
        label = values["shelf_life_text"]
        months = shelf_life_in_months(label)
        if values.get("shelf_life_months") is not None and values["shelf_life_months"] != months:
            raise ValueError("Shelf-life text and months do not agree")
        values["shelf_life_months"] = months
    elif "shelf_life_months" in values:
        months = values["shelf_life_months"]
        values["shelf_life_text"] = f"{months} ماه" if months is not None else None
    return values


class ProductOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    sku: str
    barcode: str | None = None
    shelf_life_months: int | None = None
    shelf_life_text: str | None = None
    date_calendar: DateCalendar
    calendar_type: DateCalendar
    name: str
    brand: str
    category: str | None
    description: str
    weight_or_volume: str | None
    base_price_minor: int
    sale_price_minor: int
    discount_percent: int
    currency: str
    visual_key: str
    image_url: str | None
    demo: bool


class PlacementOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    product_id: str
    shelf_id: str
    position_x: float
    position_y: float
    position_z: float
    side: int
    visual_key: str
    visual_variant: int
    kind: int
    label_group: str


class CommentCreate(BaseModel):
    text: str = Field(min_length=1, max_length=300)

    @field_validator("text")
    @classmethod
    def strip_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Comment cannot be blank")
        return value


class ProductCreate(BaseModel):
    id: str = Field(default_factory=lambda: "P-" + uuid4().hex, min_length=1, max_length=80)
    sku: str = Field(default_factory=lambda: "SKU-" + uuid4().hex, min_length=1, max_length=100)
    barcode: str | None = Field(default=None, min_length=1, max_length=100)
    shelf_life_months: int | None = Field(default=None, gt=0)
    shelf_life_text: str | None = Field(default=None, max_length=120)
    date_calendar: DateCalendar = Field(default="JALALI", validation_alias=AliasChoices("date_calendar", "calendar_type"))
    name: str = Field(min_length=1, max_length=120)
    brand: str = Field(max_length=120)
    category: str | None = Field(default=None, max_length=120)
    description: str
    weight_or_volume: str | None = Field(default=None, max_length=80)
    base_price_minor: int = Field(ge=0)
    sale_price_minor: int = Field(ge=0)
    currency: str = Field(default="IRR", min_length=3, max_length=3)
    visual_key: str | None = Field(default=None, max_length=80)
    image_url: str | None = Field(default=None, max_length=500)
    demo: bool = True

    @field_validator("name", "brand", "category", "description", "weight_or_volume", "barcode", "shelf_life_text", mode="before")
    @classmethod
    def normalize_text(cls, value):
        return normalize_persian_yeh(value)

    @model_validator(mode="after")
    def check_prices(self):
        if self.sale_price_minor > self.base_price_minor:
            raise ValueError("Sale price cannot exceed base price")
        if self.visual_key is None:
            self.visual_key = self.id
        values = {"shelf_life_months": self.shelf_life_months}
        if self.shelf_life_text is not None:
            values["shelf_life_text"] = self.shelf_life_text
        sync_shelf_life(values)
        self.shelf_life_months = values["shelf_life_months"]
        self.shelf_life_text = values["shelf_life_text"]
        return self


class BatchCreate(BaseModel):
    batch_number: str | None = Field(default=None, max_length=100)
    production_date: str
    expiry_date: str | None = None

    @field_validator("batch_number", mode="before")
    @classmethod
    def normalize_batch_number(cls, value):
        return normalize_persian_yeh(value)

    @field_validator("production_date", "expiry_date", mode="before")
    @classmethod
    def normalize_date(cls, value):
        if isinstance(value, date):
            return value.isoformat()
        if isinstance(value, str):
            value = value.translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789"))
            import re
            if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
                raise ValueError("Expected YYYY-MM-DD")
        return value

    @model_validator(mode="after")
    def check_dates(self):
        if self.expiry_date and self.expiry_date < self.production_date:
            raise ValueError("Expiry cannot precede production")
        return self


class ShelfLifeUpdate(BaseModel):
    shelf_life_months: int | None = Field(default=None, gt=0)
    shelf_life_text: str | None = Field(default=None, max_length=120)


class ProductUpdate(BaseModel):
    date_calendar: DateCalendar | None = Field(default=None, validation_alias=AliasChoices("date_calendar", "calendar_type"))
    shelf_life_months: int | None = Field(default=None, gt=0)
    shelf_life_text: str | None = Field(default=None, max_length=120)
    name: str | None = Field(default=None, min_length=1, max_length=120)
    brand: str | None = Field(default=None, max_length=120)
    category: str | None = Field(default=None, max_length=120)
    description: str | None = None
    barcode: str | None = Field(default=None, min_length=1, max_length=100)
    weight_or_volume: str | None = Field(default=None, max_length=80)
    base_price_minor: int | None = Field(default=None, ge=0)
    sale_price_minor: int | None = Field(default=None, ge=0)

    @field_validator("name", "brand", "category", "description", "weight_or_volume", "barcode", "shelf_life_text", mode="before")
    @classmethod
    def normalize_text(cls, value):
        return normalize_persian_yeh(value)


class BatchOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    product_id: str
    batch_number: str | None
    production_date: str
    expiry_date: str | None
    expiry_date_source: Literal["packaging", "calculated"] | None


class StockSet(BaseModel):
    quantity: int = Field(ge=0)


class PlacementAssignment(BaseModel):
    group: str = Field(min_length=1, max_length=100)
    category: str | None = Field(default=None, max_length=120)


class StockOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    placement_id: str
    batch_id: int
    quantity: int


class CommentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    product_id: str
    text: str
    author_label: str | None
    created_at: datetime
    is_demo: bool


class CartAdd(BaseModel):
    productId: str
    quantity: int = Field(default=1, ge=1, le=999)
    placementId: str | None = None


class CartQuantity(BaseModel):
    quantity: int = Field(ge=1, le=999)
