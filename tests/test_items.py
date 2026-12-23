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

RICE = {"name": "Rice", "section": "Dry groceries", "unit": "kg"}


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
    assert client.get("/api/items").json() == [{"id": created.json()["id"], **RICE}]


@pytest.mark.parametrize(
    "change", [{"name": "   "}, {"section": "Toys"}, {"unit": "bags"}]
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


def test_delete(client):
    item_id = client.post("/api/items", json=RICE).json()["id"]
    assert client.delete(f"/api/items/{item_id}").status_code == 204
    assert client.get("/api/items").json() == []


def test_missing_item_is_404(client):
    assert client.put("/api/items/999", json=RICE).status_code == 404
    assert client.delete("/api/items/999").status_code == 404
