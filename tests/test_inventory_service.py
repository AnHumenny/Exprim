from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.database.connection import Base
from app.models import (
    InventoryLot,
    MarketplaceAccount,
    Product,
    Purchase,
    PurchaseItem,
    Sale,
    SaleCostAllocation,
    SaleItem,
)
from app.services.inventory_service import recalculate_product_fifo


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


def test_fifo_allocation(session):
    """Проверяет списание товара из партий в порядке FIFO."""
    product = create_product(session)

    first_purchase = Purchase(purchase_date=date(2026, 12, 1))
    second_purchase = Purchase(purchase_date=date(2026, 12, 3))

    session.add_all([first_purchase, second_purchase])
    session.flush()

    first_item = PurchaseItem(
        purchase_id=first_purchase.id,
        product_id=product.id,
        quantity=1,
        unit_cost=Decimal("800.00"),
    )
    second_item = PurchaseItem(
        purchase_id=second_purchase.id,
        product_id=product.id,
        quantity=3,
        unit_cost=Decimal("1000.00"),
    )

    session.add_all([first_item, second_item])
    session.flush()

    account = MarketplaceAccount(
        marketplace="Ozon",
        name="Тестовый аккаунт Ozon",
    )
    session.add(account)
    session.flush()

    first_sale = Sale(
        marketplace_account_id=account.id,
        sale_date=date(2026, 12, 5),
    )
    second_sale = Sale(
        marketplace_account_id=account.id,
        sale_date=date(2026, 12, 6),
    )

    session.add_all([first_sale, second_sale])
    session.flush()

    first_sale_item = SaleItem(
        sale_id=first_sale.id,
        product_id=product.id,
        quantity=2,
        unit_price=Decimal("1500.00"),
    )
    second_sale_item = SaleItem(
        sale_id=second_sale.id,
        product_id=product.id,
        quantity=1,
        unit_price=Decimal("1500.00"),
    )

    session.add_all([first_sale_item, second_sale_item])
    session.flush()

    result = recalculate_product_fifo(session, product.id)

    allocations = session.scalars(
        select(SaleCostAllocation)
        .where(SaleCostAllocation.sale_item_id == first_sale_item.id)
        .order_by(SaleCostAllocation.id)
    ).all()

    assert len(allocations) == 2
    assert allocations[0].quantity == 1
    assert allocations[0].unit_cost == Decimal("800.00")
    assert allocations[1].quantity == 1
    assert allocations[1].unit_cost == Decimal("1000.00")
    assert result["total_cogs"] == Decimal("2800.00")


def test_inventory_remaining_balance(session):
    """Проверяет количество и стоимость оставшегося товара."""
    product = create_product(session)

    purchase = Purchase(purchase_date=date(2026, 12, 1))
    session.add(purchase)
    session.flush()

    purchase_item = PurchaseItem(
        purchase_id=purchase.id,
        product_id=product.id,
        quantity=5,
        unit_cost=Decimal("600.00"),
    )
    session.add(purchase_item)
    session.flush()

    account = MarketplaceAccount(
        marketplace="Ozon",
        name="Тестовый аккаунт Ozon",
    )
    session.add(account)
    session.flush()

    sale = Sale(
        marketplace_account_id=account.id,
        sale_date=date(2026, 12, 5),
    )
    session.add(sale)
    session.flush()

    sale_item = SaleItem(
        sale_id=sale.id,
        product_id=product.id,
        quantity=2,
        unit_price=Decimal("1200.00"),
    )
    session.add(sale_item)
    session.flush()

    result = recalculate_product_fifo(session, product.id)

    assert result["remaining_quantity"] == 3
    assert result["remaining_value"] == Decimal("1800.00")
    assert result["total_cogs"] == Decimal("1200.00")


def test_insufficient_inventory(session):
    """Проверяет отказ от продажи при недостаточном остатке."""
    product = create_product(session)

    purchase = Purchase(purchase_date=date(2026, 12, 1))
    session.add(purchase)
    session.flush()

    purchase_item = PurchaseItem(
        purchase_id=purchase.id,
        product_id=product.id,
        quantity=1,
        unit_cost=Decimal("800.00"),
    )
    session.add(purchase_item)
    session.flush()

    account = MarketplaceAccount(
        marketplace="Ozon",
        name="Тестовый аккаунт Ozon",
    )
    session.add(account)
    session.flush()

    sale = Sale(
        marketplace_account_id=account.id,
        sale_date=date(2026, 12, 5),
    )
    session.add(sale)
    session.flush()

    sale_item = SaleItem(
        sale_id=sale.id,
        product_id=product.id,
        quantity=2,
        unit_price=Decimal("1500.00"),
    )
    session.add(sale_item)
    session.flush()

    with pytest.raises(ValueError, match="Недостаточно товара"):
        recalculate_product_fifo(session, product.id)

    session.rollback()

    remaining_lots = session.scalars(
        select(InventoryLot).where(
            InventoryLot.product_id == product.id
        )
    ).all()

    assert remaining_lots == []


def test_fifo_recalculation_after_backdated_sale(session):
    """Проверяет пересчёт FIFO после добавления продажи задним числом."""
    product = create_product(session)

    purchase = Purchase(purchase_date=date(2026, 12, 1))
    session.add(purchase)
    session.flush()

    purchase_item = PurchaseItem(
        purchase_id=purchase.id,
        product_id=product.id,
        quantity=5,
        unit_cost=Decimal("800.00"),
    )
    session.add(purchase_item)
    session.flush()

    account = MarketplaceAccount(
        marketplace="Ozon",
        name="Тестовый аккаунт Ozon",
    )
    session.add(account)
    session.flush()

    later_sale = Sale(
        marketplace_account_id=account.id,
        sale_date=date(2026, 12, 6),
    )
    session.add(later_sale)
    session.flush()

    later_sale_item = SaleItem(
        sale_id=later_sale.id,
        product_id=product.id,
        quantity=2,
        unit_price=Decimal("1500.00"),
    )
    session.add(later_sale_item)
    session.flush()

    first_result = recalculate_product_fifo(session, product.id)

    assert first_result["remaining_quantity"] == 3

    earlier_sale = Sale(
        marketplace_account_id=account.id,
        sale_date=date(2026, 12, 4),
    )
    session.add(earlier_sale)
    session.flush()

    earlier_sale_item = SaleItem(
        sale_id=earlier_sale.id,
        product_id=product.id,
        quantity=1,
        unit_price=Decimal("1500.00"),
    )
    session.add(earlier_sale_item)
    session.flush()

    result = recalculate_product_fifo(session, product.id)

    session.flush()

    later_allocation = session.scalars(
        select(SaleCostAllocation).where(
            SaleCostAllocation.sale_item_id == later_sale_item.id
        )
    ).all()

    earlier_allocation = session.scalars(
        select(SaleCostAllocation).where(
            SaleCostAllocation.sale_item_id == earlier_sale_item.id
        )
    ).all()

    assert result["remaining_quantity"] == 2
    assert result["remaining_value"] == Decimal("1600.00")
    assert result["total_cogs"] == Decimal("2400.00")
    assert sum(item.quantity for item in later_allocation) == 2
    assert sum(item.quantity for item in earlier_allocation) == 1