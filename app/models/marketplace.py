from datetime import datetime

from sqlalchemy import (
    DateTime,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.connection import Base


class MarketplaceAccount(Base):
    """Модель аккаунта продавца на маркетплейсе."""

    __tablename__ = "marketplace_accounts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    marketplace: Mapped[str] = mapped_column(String(50), nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)

    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        server_default=func.now(),
        nullable=False,
    )

    products = relationship(
        "MarketplaceProduct",
        back_populates="account",
    )


class MarketplaceProduct(Base):
    """Модель связи внутреннего товара с идентификатором маркетплейса."""

    __tablename__ = "marketplace_products"

    __table_args__ = (
        UniqueConstraint(
            "marketplace_account_id",
            "external_id",
            name="uq_marketplace_external_product",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)

    product_id: Mapped[int] = mapped_column(
        ForeignKey("products.id"),
        nullable=False,
    )

    marketplace_account_id: Mapped[int] = mapped_column(
        ForeignKey("marketplace_accounts.id"),
        nullable=False,
    )

    external_id: Mapped[str] = mapped_column(String(100), nullable=False)

    product = relationship("Product")
    account = relationship(
        "MarketplaceAccount",
        back_populates="products",
    )
