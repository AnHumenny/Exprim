from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    DateTime,
    ForeignKey,
    Integer,
    Numeric
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.connection import Base


class InventoryLot(Base):
    """Модель складской партии товара для расчёта себестоимости FIFO."""

    __tablename__ = "inventory_lots"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)

    product_id: Mapped[int] = mapped_column(
        ForeignKey("products.id"),
        nullable=False,
    )

    purchase_item_id: Mapped[int] = mapped_column(
        ForeignKey("purchase_items.id"),
        nullable=False,
        unique=True,
    )

    initial_quantity: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    remaining_quantity: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    unit_cost: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        nullable=False,
    )

    received_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
    )

    product = relationship("Product")
    purchase_item = relationship("PurchaseItem")
