from typing import Annotated, Literal

from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict, StringConstraints
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session as DbSession

from app.db import Item, Session

app = FastAPI(title="Home Grocery Inventory")


class ItemIn(BaseModel):
    name: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)
    ]
    section: Literal[
        "Dry groceries",
        "Oils and liquids",
        "Produce",
        "Meat and fish",
        "Dairy and eggs",
    ]
    unit: Literal["kg", "g", "L", "ml", "pieces"]


class ItemOut(ItemIn):
    model_config = ConfigDict(from_attributes=True)

    id: int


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
def list_items(db: Db):
    return db.scalars(select(Item).order_by(Item.name)).all()


@app.post("/api/items", response_model=ItemOut, status_code=201)
def add_item(data: ItemIn, db: Db):
    return save(db, Item(**data.model_dump()))


@app.put("/api/items/{item_id}", response_model=ItemOut)
def edit_item(data: ItemIn, item: FoundItem, db: Db):
    for field, value in data.model_dump().items():
        setattr(item, field, value)
    return save(db, item)


@app.delete("/api/items/{item_id}", status_code=204)
def delete_item(item: FoundItem, db: Db):
    db.delete(item)
    db.commit()
