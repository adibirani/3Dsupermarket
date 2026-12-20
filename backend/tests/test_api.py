from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import create_app
from app.models import Comment, Placement, Product
from app.models import Cart, CartItem
from seed.seed_data import make_seed


@pytest.fixture()
def client():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    TestingSession = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    Base.metadata.create_all(engine)
    products, placements = make_seed()
    with TestingSession.begin() as db:
        db.add_all(products); db.add_all(placements)
        db.flush()
        db.add(Comment(product_id=products[0].id, text="نمونهٔ نمایشی", is_demo=True))

    app = create_app()
    def override_db():
        db = TestingSession()
        try: yield db
        finally: db.close()
    app.dependency_overrides[get_db] = override_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    engine.dispose()


def test_health_catalog_and_placement_relationships(client):
    assert client.get("/api/v1/health").json() == {"status": "ok"}
    products = client.get("/api/v1/products").json()
    placements = client.get("/api/v1/store/placements").json()
    assert len(placements) == 648
    assert 0 < len(products) < len(placements)
    assert {p["product_id"] for p in placements} <= {p["id"] for p in products}
    assert client.get(f"/api/v1/products/{products[0]['id']}").status_code == 200


def test_comments_validate_and_persist(client):
    product_id = client.get("/api/v1/products").json()[0]["id"]
    assert client.get(f"/api/v1/products/{product_id}/comments").json()[0]["is_demo"] is True
    response = client.post(f"/api/v1/products/{product_id}/comments", json={"text": "دیدگاه جدید"})
    assert response.status_code == 201 and response.json()["is_demo"] is False
    assert len(client.get(f"/api/v1/products/{product_id}/comments").json()) == 2
    assert client.post(f"/api/v1/products/{product_id}/comments", json={"text": " "}).status_code == 422
    assert client.post(f"/api/v1/products/{product_id}/comments", json={"text": "x" * 301}).status_code == 422


def test_cart_add_update_remove_discount_totals_and_guest_persistence(client):
    products = client.get("/api/v1/products").json()
    discounted = next(p for p in products if p["discount_percent"] == 20)
    placements = client.get("/api/v1/store/placements").json()
    same_product_placements = [p for p in placements if p["product_id"] == discounted["id"]]
    assert len(same_product_placements) >= 2
    headers = {"X-Cart-Id": "guest-test-123"}
    assert client.get("/api/v1/cart", headers=headers).json()["items"] == []
    state = client.post("/api/v1/cart/items", headers=headers, json={"productId": discounted["id"], "quantity": 1}).json()
    state = client.post("/api/v1/cart/items", headers=headers, json={"productId": discounted["id"], "quantity": 2}).json()
    assert len(state["items"]) == 1
    row = state["items"][0]
    assert row["quantity"] == 3 and row["unitPriceMinor"] == discounted["sale_price_minor"]
    assert row["subtotalMinor"] == discounted["sale_price_minor"] * 3
    assert state["totalMinor"] == row["subtotalMinor"]
    state = client.patch(f"/api/v1/cart/items/{discounted['id']}", headers=headers, json={"quantity": 2}).json()
    assert state["totalQuantity"] == 2
    assert client.patch(f"/api/v1/cart/items/{discounted['id']}", headers=headers, json={"quantity": 0}).status_code == 422
    assert client.get("/api/v1/cart", headers=headers).json()["totalQuantity"] == 2
    state = client.delete(f"/api/v1/cart/items/{discounted['id']}", headers=headers).json()
    assert state["items"] == [] and state["totalMinor"] == 0


def test_unknown_products_and_cart_header(client):
    assert client.get("/api/v1/products/missing").status_code == 404
    assert client.get("/api/v1/cart").status_code == 400
    assert client.post("/api/v1/cart/items", headers={"X-Cart-Id":"guest-x"}, json={"productId":"missing","quantity":1}).status_code == 404


def test_product_barcode_and_batch_api(client):
    product = dict(id="batch-product", sku="batch-sku", barcode="123456789", shelf_life_months=24,
                   name="Test", brand="Test", description="Test", base_price_minor=1000,
                   sale_price_minor=800, visual_key="test", date_calendar="GREGORIAN")
    response = client.post("/api/v1/products", json=product)
    assert response.status_code == 201 and response.json()["discount_percent"] == 20
    assert client.post("/api/v1/products", json={**product, "id":"other", "sku":"other"}).status_code == 409
    url = "/api/v1/products/batch-product/batches"
    first = client.post(url, json={"production_date":"2024-02-29"})
    assert first.status_code == 201 and first.json()["expiry_date"] == "2026-02-28"
    assert client.patch("/api/v1/products/batch-product/shelf-life", json={"shelf_life_months":12}).status_code == 200
    second = client.post(url, json={"production_date":"2025-01-01", "expiry_date":"2027-01-01"})
    assert second.json()["expiry_date_source"] == "packaging"
    assert client.post(url, json={"production_date":"2025-01-01", "expiry_date":"2024-01-01"}).status_code == 422
    assert client.get(url).json()[0]["expiry_date"] == "2026-02-28"
    client.patch("/api/v1/products/batch-product/shelf-life", json={"shelf_life_months":None})
    assert client.post(url, json={"production_date":"2025-01-01"}).json()["expiry_date"] is None


def test_management_product_create_and_edit(client):
    response = client.post("/api/v1/products", json={
        "name": "محصول آزمایشی", "brand": "برند", "description": "",
        "barcode": "admin-123", "base_price_minor": 1000, "sale_price_minor": 800,
        "demo": False,
    })
    assert response.status_code == 201
    product = response.json()
    assert product["id"] and product["sku"] and product["visual_key"] == product["id"]
    assert product["date_calendar"] == "JALALI" and product["currency"] == "IRR"
    url = "/api/v1/products/" + product["id"]
    result = client.patch(url, json={"name": "نام تازه", "category": "خوراکی",
                                     "base_price_minor": 2000, "sale_price_minor": 1500})
    assert result.status_code == 200 and result.json()["discount_percent"] == 25
    assert client.patch(url, json={"base_price_minor": 100}).status_code == 422
    assert client.patch(url, json={"name": None}).status_code == 422
    assert client.get(url).json()["name"] == "نام تازه"
    assert client.post(url + "/batches", json={"production_date": "1403-01-01"}).status_code == 201
    assert client.patch(url, json={"date_calendar": "GREGORIAN"}).status_code == 409
    assert client.patch(url, json={"barcode": None}).json()["barcode"] is None


def test_management_duplicate_barcode_does_not_save_other_changes(client):
    products = client.get("/api/v1/products").json()
    first, second = products[:2]
    assert client.patch("/api/v1/products/" + first["id"], json={"barcode": "duplicate-test"}).status_code == 200
    url = "/api/v1/products/" + second["id"]
    result = client.patch(url, json={"barcode": "duplicate-test", "name": "نام ناموفق"})
    assert result.status_code == 409
    assert client.get(url).json()["name"] == second["name"]


def test_management_normalizes_arabic_yeh(client):
    response = client.post("/api/v1/products", json={
        "name": "شير", "brand": "پگاهي", "category": "لبنيات",
        "description": "توصيف", "weight_or_volume": "ليتر",
        "barcode": "TEST-ي", "base_price_minor": 100, "sale_price_minor": 90,
    })
    assert response.status_code == 201
    product = response.json()
    assert [product[key] for key in ("name", "brand", "category", "description", "weight_or_volume", "barcode")] == [
        "شیر", "پگاهی", "لبنیات", "توصیف", "لیتر", "TEST-ی"]
    url = "/api/v1/products/" + product["id"]
    updated = client.patch(url, json={"name": "شير تازه"})
    assert updated.json()["name"] == "شیر تازه"
    batch = client.post(url + "/batches", json={"batch_number": "سري", "production_date": "1403-01-01"})
    assert batch.status_code == 201 and batch.json()["batch_number"] == "سری"


def test_product_stock_summary_totals_registered_placements(client):
    placements = client.get("/api/v1/store/placements").json()
    first = placements[0]
    second = next(p for p in placements[1:] if p["product_id"] == first["product_id"])
    product_url = "/api/v1/products/" + first["product_id"]
    batch = client.post(product_url + "/batches", json={"production_date": "1403-01-01"}).json()
    other_batch = client.post(product_url + "/batches", json={"production_date": "1403-02-01"}).json()
    assert first["product_id"] not in client.get("/api/v1/products/stock-summary").json()
    for placement, row, quantity in ((first, batch, 4), (second, batch, 3), (first, other_batch, 0)):
        url = f"/api/v1/store/placements/{placement['id']}/stock/{row['id']}"
        assert client.put(url, json={"quantity": quantity}).status_code == 200
    summary = client.get("/api/v1/products/stock-summary")
    assert summary.status_code == 200 and summary.json()[first["product_id"]] == 7
    for placement in (first, second):
        url = f"/api/v1/store/placements/{placement['id']}/stock/{batch['id']}"
        assert client.put(url, json={"quantity": 0}).status_code == 200
    assert client.get("/api/v1/products/stock-summary").json()[first["product_id"]] == 0


def test_cart_reserves_placement_stock_and_releases_it(client):
    placement = client.get("/api/v1/store/placements").json()[0]
    product = placement["product_id"]
    batch = client.post(f"/api/v1/products/{product}/batches", json={"production_date": "1403-01-01"}).json()
    url = f"/api/v1/store/placements/{placement['id']}/stock/{batch['id']}"
    assert client.put(url, json={"quantity": 12}).status_code == 200
    headers = {"X-Cart-Id": "stock-test"}
    response = client.post("/api/v1/cart/items", headers=headers,
                           json={"productId": product, "placementId": placement["id"], "quantity": 12})
    assert response.status_code == 200
    assert response.json()["placementAvailability"][placement["id"]] == 0
    assert client.post("/api/v1/cart/items", headers=headers, json={"productId": product}).status_code == 409
    assert client.post("/api/v1/cart/items", headers={"X-Cart-Id": "other-cart"},
                       json={"productId": product}).status_code == 409
    released = client.patch(f"/api/v1/cart/items/{product}", headers=headers, json={"quantity": 5})
    assert released.json()["placementAvailability"][placement["id"]] == 7
    removed = client.delete(f"/api/v1/cart/items/{product}", headers=headers)
    assert removed.json()["placementAvailability"][placement["id"]] == 12


def test_product_shelf_life_and_weight_accept_text(client):
    response = client.post("/api/v1/products", json={
        "name": "محصول متنی", "brand": "", "description": "",
        "base_price_minor": 100, "sale_price_minor": 90,
        "shelf_life_text": "۶ ماه", "weight_or_volume": "دو بسته ۲۵۰ گرمی",
    })
    assert response.status_code == 201
    product = response.json()
    assert product["shelf_life_text"] == "۶ ماه" and product["shelf_life_months"] == 6
    assert product["weight_or_volume"] == "دو بسته ۲۵۰ گرمی"
    url = "/api/v1/products/" + product["id"]
    batch = client.post(url + "/batches", json={"production_date": "1403-01-01"})
    assert batch.json()["expiry_date"] == "1403-07-01"
    updated = client.patch(url, json={"shelf_life_text": "تا تاریخ درج‌شده روی بسته"})
    assert updated.status_code == 200 and updated.json()["shelf_life_months"] is None
    assert client.get(url + "/batches").json()[0]["expiry_date"] == "1403-07-01"
    assert client.patch(url + "/shelf-life", json={"shelf_life_months": 12}).json()["shelf_life_text"] == "12 ماه"


def test_category_placement_and_single_stock_position(client):
    def create(name, category):
        response = client.post("/api/v1/products", json={
            "name": name, "category": category, "brand": "", "description": "",
            "base_price_minor": 100, "sale_price_minor": 90, "demo": False,
        })
        assert response.status_code == 201
        return "/api/v1/products/" + response.json()["id"]

    yogurt = create("ماست ساده", "ماست")
    first = client.get(yogurt + "/placement-options").json()["suggestions"][0]
    assert client.post(yogurt + "/placement", json={"group": first["group"]}).status_code == 200
    assert client.get(yogurt + "/placement-options").json()["suggestions"] == []
    second_yogurt = create("ماست چکیده", "ماست")
    second = client.get(second_yogurt + "/placement-options").json()["suggestions"][0]
    assert (second["shelf"], second["side"], second["slot"]) == (first["shelf"], first["side"], first["slot"])
    assert second["row"] != first["row"]
    assert client.post(second_yogurt + "/placement", json={"group": second["group"]}).status_code == 200
    paste = create("رب گوجه", "رب و چاشنی")
    other = client.get(paste + "/placement-options").json()["suggestions"][0]
    assert (other["shelf"], other["side"], other["slot"]) != (first["shelf"], first["side"], first["slot"])
    batch1 = client.post(yogurt + "/batches", json={"production_date": "1403-01-01"}).json()
    batch2 = client.post(yogurt + "/batches", json={"production_date": "1403-02-01"}).json()
    stock_url = "/api/v1/store/placements/" + first["primary"] + "/stock/"
    assert client.put(stock_url + str(batch1["id"]), json={"quantity": 3}).status_code == 200
    assert client.put(stock_url + str(batch2["id"]), json={"quantity": 4}).status_code == 200
    places = client.get("/api/v1/store/placements").json()
    other_facing = next(p for p in places if p["label_group"] == first["group"] and p["id"] != first["primary"])
    assert client.put(f"/api/v1/store/placements/{other_facing['id']}/stock/{batch2['id']}",
                      json={"quantity": 1}).status_code == 409
    assert client.post(paste + "/placement", json={"group": first["group"]}).status_code == 409


def test_category_preview_and_relocation_preserve_stock_and_reservations(client):
    categories = client.get("/api/v1/placement-categories").json()
    assert "آبمیوه و نوشیدنی" in categories
    response = client.post("/api/v1/products", json={
        "name": "آب پرتقال آزمایشی", "category": "غلات و صبحانه", "brand": "",
        "description": "", "base_price_minor": 100, "sale_price_minor": 90, "demo": False,
    })
    product = "/api/v1/products/" + response.json()["id"]
    first = client.get(product + "/placement-options", params={"category": "غلات و صبحانه"}).json()["suggestions"][0]
    assert client.post(product + "/placement", json={"group": first["group"], "category": "غلات و صبحانه"}).status_code == 200
    batch = client.post(product + "/batches", json={"production_date": "1403-01-01"}).json()
    stock = "/api/v1/store/placements/"
    assert client.put(stock + first["primary"] + "/stock/" + str(batch["id"]), json={"quantity": 5}).status_code == 200
    headers = {"X-Cart-Id": "preview-test-cart"}
    product_id = response.json()["id"]
    assert client.post("/api/v1/cart/items", headers=headers, json={
        "productId": product_id, "quantity": 2, "placementId": first["primary"]
    }).status_code == 200
    assert client.get(product + "/placement-options", params={"category": "نامعتبر"}).status_code == 422
    options = client.get(product + "/placement-options", params={"category": "آبمیوه و نوشیدنی"}).json()
    next_place = next(item for item in options["suggestions"] if item["group"] != first["group"])
    preview = client.get(product + "/placement-preview", params={
        "group": next_place["group"], "category": "آبمیوه و نوشیدنی"
    }).json()
    assert len(preview["cells"]) == 9
    assert preview["cells"][4]["center"] and preview["cells"][4]["row"] == next_place["row"]
    assert {cell["row"] for cell in preview["cells"]} == {next_place["row"] - 1, next_place["row"], next_place["row"] + 1}
    assert client.get(product).json()["category"] == "غلات و صبحانه"
    assert client.post(product + "/placement", json={
        "group": next_place["group"], "category": "آبمیوه و نوشیدنی"
    }).status_code == 200
    assert client.get(product).json()["category"] == "آبمیوه و نوشیدنی"
    assert client.get(stock + next_place["primary"] + "/stock").json()[0]["quantity"] == 5
    assert client.get(stock + first["primary"] + "/stock").json() == []
    assert client.patch("/api/v1/cart/items/" + product_id, headers=headers, json={"quantity": 4}).status_code == 200


def test_placement_stock_and_plan_api(client):
    placement = client.get("/api/v1/store/placements").json()[0]
    product = placement["product_id"]
    batch = client.post(f"/api/v1/products/{product}/batches", json={
        "production_date":"1400-01-01", "expiry_date":"1490-01-01", "batch_number":"B1"}).json()
    url = f"/api/v1/store/placements/{placement['id']}/stock"
    response = client.put(f"{url}/{batch['id']}", json={"quantity":4})
    assert response.status_code == 200 and response.json()["quantity"] == 4
    assert client.get(url).json()[0]["batch_id"] == batch["id"]
    plan = client.get(f"/api/v1/products/{product}/stock-plan?quantity=5").json()
    assert plan["allocations"][0]["batch_id"] == batch["id"]
    assert plan["unfilled_quantity"] == 1
    assert client.put(f"{url}/{batch['id']}", json={"quantity":-1}).status_code == 422


def test_jalali_batch_api(client):
    product = dict(id="jalali", sku="jalali", name="Test", brand="Test", description="Test",
                   base_price_minor=10, sale_price_minor=10, visual_key="test",
                   calendar_type="JALALI", shelf_life_months=12)
    assert client.post("/api/v1/products", json=product).status_code == 201
    url = "/api/v1/products/jalali/batches"
    response = client.post(url, json={"production_date":"۱۴۰۳-۱۲-۳۰"})
    assert response.status_code == 201
    assert response.json()["production_date"] == "1403-12-30"
    assert response.json()["expiry_date"] == "1404-12-29"
    assert client.post(url, json={"production_date":"1404-12-30"}).status_code == 422


def test_product_calendar_default_and_updates(client):
    product = dict(id="default-calendar", sku="default-calendar", name="Test", brand="Test",
                   description="Test", base_price_minor=10, sale_price_minor=10, visual_key="test")
    response = client.post("/api/v1/products", json=product)
    assert response.status_code == 201 and response.json()["date_calendar"] == "JALALI"
    url = "/api/v1/products/default-calendar"
    assert client.patch(url, json={"date_calendar":"GREGORIAN"}).status_code == 200
    batch = client.post(url + "/batches", json={"production_date":"2024-02-29", "expiry_date":"2025-02-28"})
    assert batch.status_code == 201 and batch.json()["expiry_date_source"] == "packaging"
    assert client.patch(url, json={"date_calendar":"JALALI"}).status_code == 409
    assert client.patch(url, json={"shelf_life_months":12}).status_code == 200
    assert client.get(url + "/batches").json()[0]["expiry_date"] == "2025-02-28"
    assert client.post(url + "/batches", json={"production_date":"2023-02-29"}).status_code == 422


def test_first_batch_detects_calendar_without_operator_input(client):
    product = dict(id="auto-calendar", sku="auto-calendar", name="Test", brand="Test",
                   description="Test", base_price_minor=10, sale_price_minor=10, visual_key="test")
    assert client.post("/api/v1/products", json=product).status_code == 201
    url = "/api/v1/products/auto-calendar"
    batch = client.post(url + "/batches", json={"production_date":"2026-01-15"})
    assert batch.status_code == 201
    assert client.get(url).json()["date_calendar"] == "GREGORIAN"
    assert client.post(url + "/batches", json={"production_date":"1403-12-30"}).status_code == 422
    assert client.post(url + "/batches", json={"production_date":"2026-01-15", "expiry_date":"1405-01-01"}).status_code == 422


def test_comments_and_cart_survive_database_reopen(tmp_path):
    path = tmp_path / "persistence.db"
    url = f"sqlite:///{path.as_posix()}"
    engine = create_engine(url, connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine, expire_on_commit=False)
    products, _ = make_seed()
    product_id = products[0].id
    with Session.begin() as db:
        db.add(products[0])
        db.add(Comment(product_id=product_id, text="Persisted comment", is_demo=False))
        db.add(Cart(id="restart-cart"))
        db.flush()
        db.add(CartItem(cart_id="restart-cart", product_id=product_id, quantity=2))
    engine.dispose()

    reopened = create_engine(url, connect_args={"check_same_thread": False})
    ReopenedSession = sessionmaker(bind=reopened)
    with ReopenedSession() as db:
        assert db.get(Product, product_id) is not None
        assert db.query(Comment).filter_by(product_id=product_id).count() == 1
        assert db.query(CartItem).filter_by(cart_id="restart-cart", product_id=product_id).one().quantity == 2
    reopened.dispose()
