from typing import Annotated, Literal

from fastapi import Depends, FastAPI, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session as DbSession

from app.db import Item, Session

app = FastAPI(title="Home Grocery Inventory")


class ItemIn(BaseModel):
    name: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)
    ]
    section: Literal[
        "Rice and flours",
        "Dals and pulses",
        "Spices",
        "Oils and liquids",
        "Dry groceries",
        "Produce",
        "Dairy and eggs",
        "Meat and fish",
    ]
    unit: Literal["kg", "g", "L", "ml", "pieces"]
    quantity: Annotated[float, Field(ge=0, le=100_000)] = 0


class ItemOut(ItemIn):
    model_config = ConfigDict(from_attributes=True)

    id: int
    last_added: float


class PurchaseIn(BaseModel):
    quantity: Annotated[float, Field(ge=0.001, le=100_000)]


def get_db():
    with Session() as session:
        yield session


Db = Annotated[DbSession, Depends(get_db)]


def get_item(item_id: int, db: Db) -> Item:
    item = db.get(Item, item_id)
    if item is None:
        raise HTTPException(404, "Item not found")
    return item


FoundItem = Annotated[Item, Depends(get_item)]


def save(db: DbSession, item: Item) -> Item:
    name = item.name
    db.add(item)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, f"{name} is already in the list") from None
    return item


@app.get("/api/health")
def health(db: Db):
    db.execute(select(1))
    return {"status": "ok"}


@app.get("/api/items", response_model=list[ItemOut])
def list_items(db: Db, max_quantity: Annotated[float | None, Query(ge=0)] = None):
    query = select(Item).order_by(Item.name)
    if max_quantity:
        query = query.where(Item.quantity <= max_quantity)
    return db.scalars(query).all()


@app.post("/api/items", response_model=ItemOut, status_code=201)
def add_item(data: ItemIn, db: Db):
    return save(db, Item(**data.model_dump(), last_added=data.quantity))


@app.put("/api/items/{item_id}", response_model=ItemOut)
def edit_item(data: ItemIn, item: FoundItem, db: Db):
    # Leaving the quantity out keeps the stock as it is.
    fields = data.model_dump(exclude_unset=True)
    # A corrected total is no longer "old plus the last purchase".
    if fields.get("quantity", item.quantity) != item.quantity:
        item.last_added = 0
    for field, value in fields.items():
        setattr(item, field, value)
    return save(db, item)


@app.post("/api/items/{item_id}/purchases", response_model=ItemOut)
def add_purchase(data: PurchaseIn, item: FoundItem, db: Db):
    # The database does the sum, so two people adding at once both count.
    item.quantity = func.round(Item.quantity + data.quantity, 3)
    item.last_added = data.quantity
    return save(db, item)


@app.delete("/api/items/{item_id}", status_code=204)
def delete_item(item: FoundItem, db: Db):
    db.delete(item)
    db.commit()
