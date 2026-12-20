"""Idempotent seed for the existing generated shelf layout and demo catalog."""
from sqlalchemy import select

from app.database import Base, SessionLocal, engine
from app.migrations import localize_demo, migrate, migrate_date_calendar
from app.models import Comment, Placement, Product

NAMES = ["جو دوسر", "پاستا", "برنج", "قهوه", "چای", "غلات صبحانه", "لوبیا", "شیر"]
PRICES = [2400000, 3200000, 1800000, 4500000, 2900000, 3600000, 1600000, 5200000]
COLORS = ["#d68a4a", "#79965b", "#c16344", "#e2bd65", "#547c72", "#bd9973", "#e0d4b2", "#859d85"]
BANKS = [-3.65, 0, 3.65]
HEIGHTS = [.28, .76, 1.24, 1.72]
DEMO_COMMENTS = [
    "بسته‌بندی این محصول در قفسه به‌آسانی قابل تشخیص است.",
    "نمایش قیمت و تخفیف کنار محصول، مقایسه را ساده می‌کند.",
]


def make_seed():
    products = {}
    placements = []
    for bank_index, shelf_x in enumerate(BANKS):
        for level, base in enumerate(HEIGHTS):
            for side in (-1, 1):
                for slot in range(9):
                    z = -5 + slot
                    variant = (bank_index * 3 + level + slot) % 8
                    label_group = f"label-{bank_index}-{level}-{side}-{slot}"
                    for facing in range(3):
                        kind = (bank_index * 2 + level + slot // 3) % 5
                        label_index = 7 if kind == 2 else 6 if kind == 1 else 5 if kind == 4 else variant
                        key = f"kind-{kind}-variant-{variant}"
                        if key not in products:
                            price = PRICES[variant]
                            discount = 20 if variant % 3 == 0 else 0
                            products[key] = Product(
                                id=f"P-K{kind}-V{variant}", sku=f"DEMO-K{kind}-V{variant}",
                                name=NAMES[label_index], brand="هرروز", category=None,
                                description="محصول نمایشی؛ مشخصات تجاری تأیید نشده است. قیمت نمونه بر حسب ریال.",
                                weight_or_volume=None, base_price_minor=round(price / .8) if discount else price,
                                sale_price_minor=price, discount_percent=discount, currency="IRR",
                                visual_key=key, image_url=None, demo=True)
                            products[key].name = NAMES[label_index]
                        placements.append(Placement(
                            id=f"PL-B{bank_index}-L{level}-S{side}-N{slot}-F{facing}",
                            product_id=products[key].id, shelf_id=f"SHELF-{bank_index+1}",
                            position_x=round(shelf_x + side * .29, 6), position_y=round(base + .22, 6),
                            position_z=round(z + (facing - 1) * .285, 6), side=side,
                            visual_key=key, visual_variant=variant, kind=kind, label_group=label_group))
    return list(products.values()), placements


def seed():
    migrate(engine)
    migrate_date_calendar(engine)
    localize_demo(engine)
    Base.metadata.create_all(engine)
    products, placements = make_seed()
    with SessionLocal.begin() as db:
        for product in products:
            existing = db.get(Product, product.id)
            if existing is None:
                db.add(product)
        db.flush()
        for placement in placements:
            if db.get(Placement, placement.id) is None:
                db.add(placement)
        db.flush()
        for product in products:
            has_demo = db.scalar(select(Comment.id).where(Comment.product_id == product.id, Comment.is_demo.is_(True)).limit(1))
            if has_demo is None:
                db.add_all(Comment(product_id=product.id, text=text, is_demo=True) for text in DEMO_COMMENTS)
    print(f"Seeded {len(products)} demo products and {len(placements)} placements (idempotent).")


if __name__ == "__main__":
    seed()
