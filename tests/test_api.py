import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app import database
from app.main import app


@pytest.fixture
def client(monkeypatch):
    test_engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    database.Base.metadata.create_all(bind=test_engine)
    test_session = sessionmaker(bind=test_engine, autoflush=False, expire_on_commit=False)

    def override_get_db():
        with test_session() as session:
            yield session

    monkeypatch.setattr(
        database,
        "init_db",
        lambda: database.Base.metadata.create_all(test_engine),
    )
    app.dependency_overrides[database.get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    test_engine.dispose()


def test_create_purchase_order_and_advance_status(client):
    vessel = client.post("/api/v1/vessels", json={"name": "MV Test", "imo_number": "1234567"})
    supplier = client.post(
        "/api/v1/suppliers",
        json={"name": "Harbor Supply", "email": "orders@example.com"},
    )
    item = client.post(
        "/api/v1/items",
        json={"code": "ROP-001", "name": "Mooring rope", "unit": "m", "default_unit_price": "12.50"},
    )
    assert vessel.status_code == 201
    assert supplier.status_code == 201
    assert item.status_code == 201

    order = client.post(
        "/api/v1/orders",
        json={
            "vessel_id": vessel.json()["id"],
            "supplier_id": supplier.json()["id"],
            "items": [
                {
                    "catalog_item_id": item.json()["id"],
                    "quantity": "10",
                    "unit_price": "11.25",
                }
            ],
        },
    )
    assert order.status_code == 201
    assert order.json()["status"] == "draft"
    assert order.json()["items"][0]["item_name"] == "Mooring rope"
    assert order.json()["total_amount"] == "112.50"

    submitted = client.patch(
        f"/api/v1/orders/{order.json()['id']}/status",
        json={"status": "submitted"},
    )
    assert submitted.status_code == 200
    assert submitted.json()["status"] == "submitted"

    invalid_transition = client.patch(
        f"/api/v1/orders/{order.json()['id']}/status",
        json={"status": "received"},
    )
    assert invalid_transition.status_code == 409


def test_order_requires_existing_references(client):
    response = client.post(
        "/api/v1/orders",
        json={
            "vessel_id": 999,
            "supplier_id": 999,
            "items": [{"catalog_item_id": 999, "quantity": "1", "unit_price": "1"}],
        },
    )
    assert response.status_code == 404


def test_duplicate_vessel_imo_returns_conflict(client):
    payload = {"name": "MV Test", "imo_number": "1234567"}
    assert client.post("/api/v1/vessels", json=payload).status_code == 201

    response = client.post("/api/v1/vessels", json=payload)

    assert response.status_code == 409
    assert response.json()["detail"] == "IMO number is already registered."


def test_health_check(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_dashboard_page_renders(client):
    response = client.get("/")
    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "선박 및 거래현황 대시보드" in response.text


def test_vessel_crud_and_search(client):
    v1 = client.post("/api/v1/vessels", json={"name": "MV Alpha", "imo_number": "1111111", "flag": "KR"})
    v2 = client.post("/api/v1/vessels", json={"name": "MV Beta", "imo_number": "2222222", "flag": "PA"})
    assert v1.status_code == 201
    assert v2.status_code == 201

    listed = client.get("/api/v1/vessels", params={"q": "Alpha"})
    assert listed.status_code == 200
    assert [v["name"] for v in listed.json()] == ["MV Alpha"]

    paged = client.get("/api/v1/vessels", params={"offset": 1, "limit": 1})
    assert paged.status_code == 200
    assert len(paged.json()) == 1

    fetched = client.get(f"/api/v1/vessels/{v1.json()['id']}")
    assert fetched.status_code == 200
    assert fetched.json()["flag"] == "KR"

    updated = client.patch(f"/api/v1/vessels/{v1.json()['id']}", json={"flag": "SG"})
    assert updated.status_code == 200
    assert updated.json()["flag"] == "SG"

    conflict = client.patch(f"/api/v1/vessels/{v1.json()['id']}", json={"imo_number": "2222222"})
    assert conflict.status_code == 409

    assert client.get("/api/v1/vessels/9999").status_code == 404


def test_supplier_crud_and_search(client):
    s1 = client.post("/api/v1/suppliers", json={"name": "Busan Marine", "contact_name": "Kim"})
    s2 = client.post("/api/v1/suppliers", json={"name": "Ulsan Chandlery"})
    assert s1.status_code == 201
    assert s2.status_code == 201

    listed = client.get("/api/v1/suppliers", params={"q": "Busan"})
    assert listed.status_code == 200
    assert len(listed.json()) == 1

    fetched = client.get(f"/api/v1/suppliers/{s1.json()['id']}")
    assert fetched.status_code == 200
    assert fetched.json()["contact_name"] == "Kim"

    updated = client.patch(
        f"/api/v1/suppliers/{s1.json()['id']}",
        json={"phone": "+82-51-000-0000"},
    )
    assert updated.status_code == 200
    assert updated.json()["phone"] == "+82-51-000-0000"

    assert client.get("/api/v1/suppliers/9999").status_code == 404


def test_catalog_item_crud_and_duplicate_code(client):
    i1 = client.post(
        "/api/v1/items",
        json={"code": "OIL-001", "name": "Engine Oil", "unit": "L", "default_unit_price": "8.50"},
    )
    assert i1.status_code == 201

    dup = client.post(
        "/api/v1/items",
        json={"code": "OIL-001", "name": "Other Oil", "unit": "L"},
    )
    assert dup.status_code == 409

    listed = client.get("/api/v1/items", params={"q": "OIL"})
    assert listed.status_code == 200
    assert len(listed.json()) == 1

    fetched = client.get(f"/api/v1/items/{i1.json()['id']}")
    assert fetched.status_code == 200
    assert fetched.json()["default_unit_price"] == "8.50"

    updated = client.patch(f"/api/v1/items/{i1.json()['id']}", json={"default_unit_price": "9.00"})
    assert updated.status_code == 200
    assert updated.json()["default_unit_price"] == "9.00"

    assert client.get("/api/v1/items/9999").status_code == 404


def test_order_default_price_filters_and_lifecycle(client):
    vessel = client.post("/api/v1/vessels", json={"name": "MV Horizon"}).json()
    supplier = client.post("/api/v1/suppliers", json={"name": "Port Supply"}).json()
    item = client.post(
        "/api/v1/items",
        json={"code": "LMP-01", "name": "Deck Lamp", "unit": "ea", "default_unit_price": "25.00"},
    ).json()

    order = client.post(
        "/api/v1/orders",
        json={
            "vessel_id": vessel["id"],
            "supplier_id": supplier["id"],
            "items": [{"catalog_item_id": item["id"], "quantity": "4"}],
        },
    )
    assert order.status_code == 201
    order_id = order.json()["id"]
    assert order.json()["total_amount"] == "100.00"

    for next_status in ["submitted", "approved", "ordered", "received"]:
        res = client.patch(f"/api/v1/orders/{order_id}/status", json={"status": next_status})
        assert res.status_code == 200
        assert res.json()["status"] == next_status

    # Terminal state cannot transition
    assert (
        client.patch(f"/api/v1/orders/{order_id}/status", json={"status": "cancelled"}).status_code
        == 409
    )

    # Filter by status and vessel_id
    filtered = client.get("/api/v1/orders", params={"status": "received", "vessel_id": vessel["id"]})
    assert filtered.status_code == 200
    assert [o["id"] for o in filtered.json()] == [order_id]

    assert client.get(f"/api/v1/orders/{order_id}").status_code == 200
    assert client.get("/api/v1/orders/9999").status_code == 404

    # Cancel flow
    order2 = client.post(
        "/api/v1/orders",
        json={
            "vessel_id": vessel["id"],
            "supplier_id": supplier["id"],
            "items": [{"catalog_item_id": item["id"], "quantity": "1", "unit_price": "20.00"}],
        },
    ).json()
    cancelled = client.patch(
        f"/api/v1/orders/{order2['id']}/status",
        json={"status": "cancelled"},
    )
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled"
    assert (
        client.patch(f"/api/v1/orders/{order2['id']}/status", json={"status": "submitted"}).status_code
        == 409
    )
