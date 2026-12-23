import os

from sqlalchemy import String, create_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

DATABASE_URL = os.environ.get("DATABASE_URL", "sqlite:///./grocery.db")

engine = create_engine(DATABASE_URL)
Session = sessionmaker(engine)


class Base(DeclarativeBase):
    pass


class Item(Base):
    __tablename__ = "items"

    id: Mapped[int] = mapped_column(primary_key=True)
    # NOCASE makes "Rice" and "rice" count as the same item.
    name: Mapped[str] = mapped_column(String(100, collation="NOCASE"), unique=True)
    section: Mapped[str] = mapped_column(String(50))
    unit: Mapped[str] = mapped_column(String(10))
