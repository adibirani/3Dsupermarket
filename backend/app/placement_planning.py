"""Plan one shelf position per product using unstocked demo shelf groups."""
import re
from collections import defaultdict

from fastapi import HTTPException
from sqlalchemy import select

from .models import CartStockReservation, Placement, PlacementStock, Product
from .services import lock_product_calendar

GROUP = re.compile(r"^label-(\d+)-(\d+)-(-?1)-(\d+)$")

CATEGORIES = ("ماست", "آبمیوه و نوشیدنی", "غلات و صبحانه", "رب و چاشنی",
              "شیر و لبنیات", "برنج و حبوبات", "روغن و کنسرو", "تنقلات و شیرینی",
              "نان و محصولات تازه", "مواد منجمد", "شوینده و بهداشتی", "سایر")


def category_key(value):
    normalized = (value or "").strip().replace("ي", "ی").replace("ك", "ک").casefold()
    return {"نوشیدنی های طبیعی": "آبمیوه و نوشیدنی", "نوشیدنی‌های طبیعی": "آبمیوه و نوشیدنی",
            "لبنیات": "شیر و لبنیات", "رب": "رب و چاشنی"}.get(normalized, normalized)


def shelf_groups(db):
    products = {p.id: p for p in db.scalars(select(Product))}
    stocked = set(db.scalars(select(PlacementStock.placement_id).distinct()))
    groups = defaultdict(list)
    for place in db.scalars(select(Placement)):
        if GROUP.fullmatch(place.label_group):
            groups[place.label_group].append(place)
    result = []
    for name, places in groups.items():
        match = GROUP.fullmatch(name)
        bank, level, side, slot = map(int, match.groups())
        if (len(places) != 3 or len({p.product_id for p in places}) != 1
                or any(p.shelf_id != f"SHELF-{bank + 1}" or p.side != side for p in places)):
            continue
        product = products.get(places[0].product_id)
        middle = sum(p.position_z for p in places) / len(places)
        primary = min(places, key=lambda p: (abs(p.position_z - middle), p.id))
        result.append({"group": name, "shelf": primary.shelf_id, "row": level + 1,
                       "slot": slot + 1, "side": side, "product": product,
                       "places": places, "primary": primary.id,
                       "stocked": any(p.id in stocked for p in places)})
    return result


def placement_options(db, product_id, requested_category=None):
    product = db.get(Product, product_id)
    if product is None:
        raise HTTPException(404, "Product not found")
    groups = shelf_groups(db)
    existing = db.scalars(select(Placement.label_group).where(Placement.product_id == product_id).distinct()).all()
    if existing and requested_category is None:
        return {"existing": existing, "suggestions": [], "stockPlacementId": managed_primary(db, product_id)}
    if requested_category is not None and requested_category not in CATEGORIES:
        raise HTTPException(422, "Invalid placement category")
    category = category_key(requested_category or product.category)
    if not category or product.demo or (existing and managed_primary(db, product_id) is None):
        return {"existing": [], "suggestions": []}
    assigned = [g for g in groups if not g["product"].demo and g["product"].id != product_id
                and category_key(g["product"].category)]
    related = [g for g in assigned if category_key(g["product"].category) == category]
    columns = defaultdict(set)
    for g in assigned:
        columns[(g["shelf"], g["side"], g["slot"])].add(category_key(g["product"].category))
    allowed_sides = {(g["shelf"], g["side"]) for g in related}
    candidates = []
    for g in groups:
        is_current = g["product"].id == product_id
        if not is_current and (not g["product"].demo or g["stocked"]):
            continue
        if allowed_sides and (g["shelf"], g["side"]) not in allowed_sides:
            continue
        if columns[(g["shelf"], g["side"], g["slot"])] - {category}:
            continue
        distance = min((abs(g["slot"] - r["slot"]) for r in related
                        if r["shelf"] == g["shelf"] and r["side"] == g["side"]), default=0)
        candidates.append((distance, g))
    def accessible(g):
        return (g["shelf"], g["side"]) not in {("SHELF-1", -1), ("SHELF-3", 1)}
    def edge_count(g):
        return int(g["row"] in (1, 4)) + int(g["slot"] in (1, 9))
    candidates.sort(key=lambda pair: (pair[0], not accessible(pair[1]), edge_count(pair[1]), pair[1]["shelf"],
                                      pair[1]["side"], pair[1]["slot"], pair[1]["row"]))
    return {"existing": existing, "stockPlacementId": managed_primary(db, product_id), "suggestions": [
        {key: g[key] for key in ("group", "shelf", "row", "slot", "side", "primary")}
        for _, g in candidates[:12]]}


def assign_placement(db, product_id, group, category=None):
    lock_product_calendar(db)
    product = db.get(Product, product_id)
    if product is None:
        raise HTTPException(404, "Product not found")
    category = category or product.category
    if category not in CATEGORIES:
        raise HTTPException(422, "Invalid placement category")
    options = placement_options(db, product_id, category)
    if not any(item["group"] == group for item in options["suggestions"]):
        raise HTTPException(409, "Shelf position is no longer available")
    destination = db.scalars(select(Placement).where(Placement.label_group == group)).all()
    old_primary = managed_primary(db, product_id)
    new_primary = next(item["primary"] for item in options["suggestions"] if item["group"] == group)
    if old_primary != new_primary:
        old_places = db.scalars(select(Placement).where(Placement.product_id == product_id)).all()
        if old_places:
            if old_primary is None:
                raise HTTPException(409, "Product has unmanaged shelf positions")
            old_ids = [p.id for p in old_places]
            stock_ids = db.scalars(select(PlacementStock.placement_id).where(
                PlacementStock.placement_id.in_(old_ids))).all()
            if any(pid != old_primary for pid in stock_ids):
                raise HTTPException(409, "Product has stock outside its central position")
            original_demo = db.scalar(select(Product.id).where(
                Product.demo.is_(True), Product.visual_key == old_places[0].visual_key).limit(1))
            replacement_id = original_demo or destination[0].product_id
            for place in old_places:
                place.product_id = replacement_id
            for stock in db.scalars(select(PlacementStock).where(PlacementStock.placement_id == old_primary)):
                stock.placement_id = new_primary
            for reservation in db.scalars(select(CartStockReservation).where(
                    CartStockReservation.placement_id == old_primary, CartStockReservation.product_id == product_id)):
                reservation.placement_id = new_primary
        for place in destination:
            place.product_id = product_id
    product.category = category
    db.commit()
    return placement_options(db, product_id)


def placement_preview(db, product_id, group, category):
    options = placement_options(db, product_id, category)
    if not any(item["group"] == group for item in options["suggestions"]):
        raise HTTPException(409, "Shelf position is no longer available")
    target = next(g for g in shelf_groups(db) if g["group"] == group)
    nearby = {(g["row"], g["slot"]): g for g in shelf_groups(db)
              if g["shelf"] == target["shelf"] and g["side"] == target["side"]}
    cells = []
    for row in range(target["row"] + 1, target["row"] - 2, -1):
        # Viewed from the aisle, the screen direction reverses on opposite sides.
        for offset in (-1, 0, 1):
            slot = target["slot"] + offset * (-1 if target["side"] == 1 else 1)
            neighbor = nearby.get((row, slot))
            cells.append({"row": row, "slot": slot, "center": (row, slot) == (target["row"], target["slot"]),
                          "exists": neighbor is not None,
                          "name": neighbor["product"].name if neighbor else None})
    return {"shelf": target["shelf"], "side": target["side"], "row": target["row"],
            "slot": target["slot"], "cells": cells, "proposedName": db.get(Product, product_id).name}


def managed_primary(db, product_id):
    product = db.get(Product, product_id)
    if product is None or product.demo:
        return None
    places = db.scalars(select(Placement).where(Placement.product_id == product_id)).all()
    if len(places) != 3 or len({p.label_group for p in places}) != 1 or not GROUP.fullmatch(places[0].label_group):
        return None
    middle = sum(p.position_z for p in places) / len(places)
    return min(places, key=lambda p: (abs(p.position_z - middle), p.id)).id
