from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.connection import Base


class Sale(Base):
    """Модель документа продажи на маркетплейсе."""

    __tablename__ = "sales"
    __table_args__ = (
        UniqueConstraint(
            "marketplace_account_id",
            "external_id",
            name="uq_sale_marketplace_external",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)

    marketplace_account_id: Mapped[int] = mapped_column(
        ForeignKey("marketplace_accounts.id"),
        nullable=False,
    )

    external_id: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
    )

    sale_date: Mapped[date] = mapped_column(
        Date,
        nullable=False,
    )

    status: Mapped[str] = mapped_column(
        String(30),
        default="completed",
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        server_default=func.now(),
        nullable=False,
    )

    account = relationship("MarketplaceAccount")
    items = relationship(
        "SaleItem",
        back_populates="sale",
        cascade="all, delete-orphan",
    )
    expenses = relationship(
        "Expense",
        back_populates="sale",
        cascade="all, delete-orphan",
    )


class SaleItem(Base):
    """Модель проданной позиции товара."""

    __tablename__ = "sale_items"
    __table_args__ = (
        CheckConstraint(
            "quantity > 0",
            name="ck_sale_item_quantity_positive",
        ),
        CheckConstraint(
            "unit_price >= 0",
            name="ck_sale_item_price_nonnegative",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)

    sale_id: Mapped[int] = mapped_column(
        ForeignKey("sales.id"),
        nullable=False,
    )

    product_id: Mapped[int] = mapped_column(
        ForeignKey("products.id"),
        nullable=False,
    )

    quantity: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    unit_price: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        nullable=False,
    )

    sale = relationship(
        "Sale",
        back_populates="items",
    )
    product = relationship("Product")
    cost_allocations = relationship(
        "SaleCostAllocation",
        back_populates="sale_item",
        cascade="all, delete-orphan",
    )


class SaleCostAllocation(Base):
    """Модель распределения себестоимости продажи по FIFO-партиям."""

    __tablename__ = "sale_cost_allocations"
    __table_args__ = (
        CheckConstraint(
            "quantity > 0",
            name="ck_allocation_quantity_positive",
        ),
        CheckConstraint(
            "unit_cost >= 0",
            name="ck_allocation_unit_cost_nonnegative",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)

    sale_item_id: Mapped[int] = mapped_column(
        ForeignKey("sale_items.id"),
        nullable=False,
    )

    inventory_lot_id: Mapped[int] = mapped_column(
        ForeignKey("inventory_lots.id"),
        nullable=False,
    )

    quantity: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    unit_cost: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        nullable=False,
    )

    sale_item = relationship(
        "SaleItem",
        back_populates="cost_allocations",
    )
    inventory_lot = relationship("InventoryLot")
