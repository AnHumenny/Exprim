from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.database.connection import Base
from app.models import (
    Expense,
    MarketplaceAccount,
    Sale,
    SaleCostAllocation,
    SaleItem,
)
from app.services.purchase_service import create_purchase
from app.services.sale_service import create_sale


@pytest.fixture
def session():
    """Создаёт изолированную тестовую базу данных."""
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    testing_session = sessionmaker(bind=engine, expire_on_commit=False)

    with testing_session() as db:
        yield db

    engine.dispose()


@pytest.fixture
def sale_context(session):
    """Создаёт товар, поступление и аккаунт маркетплейса."""
    from app.models import Product

    product = Product(
        sku="TEST-001",
        name="Тестовый товар",
    )
    account = MarketplaceAccount(
        marketplace="Ozon",
        name="Тестовый аккаунт Ozon",
    )

    session.add_all([product, account])
    session.flush()

    create_purchase(
        session=session,
        purchase_date=date(2026, 12, 1),
        items=[
            {
                "product_id": product.id,
                "quantity": 5,
                "unit_cost": Decimal("800.00"),
            }
        ],
    )

    return product, account


def test_create_sale_with_expenses(session, sale_context):
    """Проверяет создание продажи, расходов и FIFO-распределений."""
    product, account = sale_context

    sale = create_sale(
        session=session,
        marketplace_account_id=account.id,
        sale_date=date(2026, 12, 5),
        external_id="OZON-001",
        items=[
            {
                "product_id": product.id,
                "quantity": 2,
                "unit_price": Decimal("1500.00"),
            }
        ],
        expenses=[
            {
                "expense_type": "commission",
                "amount": Decimal("300.00"),
            },
            {
                "expense_type": "logistics",
                "amount": Decimal("100.00"),
            },
            {
                "expense_type": "advertising",
                "amount": Decimal("150.00"),
            },
        ],
    )

    session.commit()

    sale_items = session.scalars(
        select(SaleItem).where(SaleItem.sale_id == sale.id)
    ).all()
    expenses = session.scalars(
        select(Expense).where(Expense.sale_id == sale.id)
    ).all()
    allocations = session.scalars(
        select(SaleCostAllocation).where(
            SaleCostAllocation.sale_item_id == sale_items[0].id
        )
    ).all()

    assert len(sale_items) == 1
    assert len(expenses) == 3
    assert len(allocations) == 1
    assert allocations[0].quantity == 2
    assert allocations[0].unit_cost == Decimal("800.00")


def test_create_sale_with_insufficient_inventory(session, sale_context):
    """Проверяет отказ от продажи при недостаточном остатке."""
    product, account = sale_context

    with pytest.raises(ValueError, match="Недостаточно товара"):
        create_sale(
            session=session,
            marketplace_account_id=account.id,
            sale_date=date(2026, 12, 5),
            items=[
                {
                    "product_id": product.id,
                    "quantity": 6,
                    "unit_price": Decimal("1500.00"),
                }
            ],
        )

    session.rollback()

    sales = session.scalars(select(Sale)).all()
    assert sales == []


def test_duplicate_external_id(session, sale_context):
    """Проверяет защиту от повторной загрузки продажи."""
    product, account = sale_context

    sale_data = {
        "session": session,
        "marketplace_account_id": account.id,
        "sale_date": date(2026, 12, 5),
        "external_id": "OZON-001",
        "items": [
            {
                "product_id": product.id,
                "quantity": 1,
                "unit_price": Decimal("1500.00"),
            }
        ],
    }

    create_sale(**sale_data)
    session.commit()

    with pytest.raises(ValueError, match="уже существует"):
        create_sale(**sale_data)


def test_create_sale_with_invalid_quantity(session, sale_context):
    """Проверяет запрет продажи с некорректным количеством."""
    product, account = sale_context

    with pytest.raises(ValueError, match="Количество товара"):
        create_sale(
            session=session,
            marketplace_account_id=account.id,
            sale_date=date(2026, 12, 5),
            items=[
                {
                    "product_id": product.id,
                    "quantity": 0,
                    "unit_price": Decimal("1500.00"),
                }
            ],
        )

    session.rollback()

    sales = session.scalars(select(Sale)).all()
    assert sales == []
