from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.database.connection import Base
from app.models import InventoryLot, Product, Purchase, PurchaseItem
from app.services.purchase_service import create_purchase


@pytest.fixture
def session():
    """Создаёт изолированную тестовую базу данных."""
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    testing_session = sessionmaker(bind=engine, expire_on_commit=False)

    with testing_session() as db:
        yield db

    engine.dispose()


def create_product(session):
    """Создаёт тестовый товар и возвращает его."""
    product = Product(
        sku="TEST-001",
        name="Тестовый товар",
    )
    session.add(product)
    session.flush()
    return product


def test_create_purchase(session):
    """Проверяет создание поступления и складской партии."""
    product = create_product(session)

    purchase = create_purchase(
        session=session,
        purchase_date=date(2026, 12, 1),
        supplier="Тестовый поставщик",
        items=[
            {
                "product_id": product.id,
                "quantity": 5,
                "unit_cost": Decimal("800.00"),
            }
        ],
    )

    session.commit()

    saved_purchase = session.get(Purchase, purchase.id)
    purchase_items = session.scalars(
        select(PurchaseItem).where(
            PurchaseItem.purchase_id == purchase.id
        )
    ).all()
    lots = session.scalars(
        select(InventoryLot).where(
            InventoryLot.product_id == product.id
        )
    ).all()

    assert saved_purchase is not None
    assert saved_purchase.supplier == "Тестовый поставщик"
    assert len(purchase_items) == 1
    assert len(lots) == 1
    assert lots[0].initial_quantity == 5
    assert lots[0].remaining_quantity == 5
    assert lots[0].unit_cost == Decimal("800.00")


def test_create_purchase_with_invalid_quantity(session):
    """Проверяет отказ от создания поступления с некорректным количеством."""
    product = create_product(session)

    with pytest.raises(ValueError, match="Количество товара"):
        create_purchase(
            session=session,
            purchase_date=date(2026, 12, 1),
            items=[
                {
                    "product_id": product.id,
                    "quantity": 0,
                    "unit_cost": Decimal("800.00"),
                }
            ],
        )

    session.rollback()

    purchases = session.scalars(select(Purchase)).all()
    assert purchases == []


def test_create_purchase_with_unknown_product(session):
    """Проверяет отказ от поступления несуществующего товара."""
    with pytest.raises(ValueError, match="Товары не найдены"):
        create_purchase(
            session=session,
            purchase_date=date(2026, 12, 1),
            items=[
                {
                    "product_id": 999,
                    "quantity": 5,
                    "unit_cost": Decimal("800.00"),
                }
            ],
        )

    purchases = session.scalars(select(Purchase)).all()
    assert purchases == []


def test_create_empty_purchase(session):
    """Проверяет запрет создания пустого поступления."""
    with pytest.raises(ValueError, match="хотя бы одну позицию"):
        create_purchase(
            session=session,
            purchase_date=date(2026, 12, 1),
            items=[],
        )
