import os
import tempfile

# Must be set before app.db is imported, so tests never touch the real database.
os.environ["DATABASE_URL"] = f"sqlite:///{tempfile.mkdtemp()}/test.db"

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import delete

from app.db import Item, Session
from app.main import app

RICE = {"name": "Rice", "section": "Rice and flours", "unit": "kg", "quantity": 5}


@pytest.fixture(scope="session", autouse=True)
def database():
    command.upgrade(Config("alembic.ini"), "head")


@pytest.fixture
def client():
    with Session.begin() as session:
        session.execute(delete(Item))
    return TestClient(app)


def test_health(client):
    assert client.get("/api/health").json() == {"status": "ok"}


def test_add_and_list(client):
    created = client.post("/api/items", json=RICE)
    assert created.status_code == 201
    assert client.get("/api/items").json() == [
        {"id": created.json()["id"], **RICE, "last_added": 5}
    ]


def test_filter_by_max_quantity(client):
    client.post("/api/items", json=RICE)
    client.post("/api/items", json={**RICE, "name": "Poha", "quantity": 1})
    names = [i["name"] for i in client.get("/api/items?max_quantity=1").json()]
    assert names == ["Poha"]


@pytest.mark.parametrize(
    "change",
    [{"name": "   "}, {"section": "Toys"}, {"unit": "bags"}, {"quantity": -1}],
)
def test_invalid_item_is_refused(client, change):
    assert client.post("/api/items", json={**RICE, **change}).status_code == 422


def test_duplicate_name_is_refused_ignoring_case(client):
    client.post("/api/items", json=RICE)
    response = client.post("/api/items", json={**RICE, "name": " rice "})
    assert response.status_code == 409
    assert response.json()["detail"] == "rice is already in the list"


def test_edit(client):
    item_id = client.post("/api/items", json=RICE).json()["id"]
    changed = {**RICE, "name": "Basmati rice"}
    assert client.put(f"/api/items/{item_id}", json=changed).status_code == 200
    assert client.get("/api/items").json()[0]["name"] == "Basmati rice"


def test_edit_to_existing_name_is_refused(client):
    client.post("/api/items", json=RICE)
    oil = {"name": "Oil", "section": "Oils and liquids", "unit": "L"}
    oil_id = client.post("/api/items", json=oil).json()["id"]
    response = client.put(f"/api/items/{oil_id}", json={**oil, "name": "Rice"})
    assert response.status_code == 409


def stock(response):
    assert response.status_code == 200
    return response.json()["quantity"], response.json()["last_added"]


def test_purchases_add_to_the_stock(client):
    item_id = client.post("/api/items", json=RICE).json()["id"]
    url = f"/api/items/{item_id}/purchases"
    assert stock(client.post(url, json={"quantity": 0.1})) == (5.1, 0.1)
    assert stock(client.post(url, json={"quantity": 0.2})) == (5.3, 0.2)


@pytest.mark.parametrize("quantity", [0, -2, "lots", None])
def test_invalid_purchase_is_refused(client, quantity):
    item_id = client.post("/api/items", json=RICE).json()["id"]
    url = f"/api/items/{item_id}/purchases"
    assert client.post(url, json={"quantity": quantity}).status_code == 422
    assert client.get("/api/items").json()[0]["quantity"] == 5


def test_edit_changes_the_stock_only_when_the_quantity_changes(client):
    url = f"/api/items/{client.post('/api/items', json=RICE).json()['id']}"
    without = {key: RICE[key] for key in ("name", "section", "unit")}
    assert stock(client.put(url, json=without)) == (5, 5)
    assert stock(client.put(url, json=RICE)) == (5, 5)
    assert stock(client.put(url, json={**RICE, "quantity": 3})) == (3, 0)


def test_delete(client):
    item_id = client.post("/api/items", json=RICE).json()["id"]
    assert client.delete(f"/api/items/{item_id}").status_code == 204
    assert client.get("/api/items").json() == []


def test_missing_item_is_404(client):
    assert client.put("/api/items/999", json=RICE).status_code == 404
    assert client.delete("/api/items/999").status_code == 404
    purchase = client.post("/api/items/999/purchases", json={"quantity": 1})
    assert purchase.status_code == 404
