from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database.connection import Base
from app.models import MarketplaceAccount, Product
from app.services.purchase_service import create_purchase
from app.services.report_service import get_dashboard_report
from app.services.sale_service import create_sale


@pytest.fixture
def session():
    """Создаёт изолированную тестовую базу данных."""
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)

    testing_session = sessionmaker(
        bind=engine,
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
    )

    db_session = testing_session()

    yield db_session

    db_session.close()
    engine.dispose()


def create_sample_data(session):
    """Создаёт тестовые поступления, продажи и расходы."""

    product_a = Product(
        sku="REPORT-A",
        name="Товар А",
    )
    product_b = Product(
        sku="REPORT-B",
        name="Товар Б",
    )

    ozon = MarketplaceAccount(
        marketplace="Ozon",
        name="Ozon",
    )
    wildberries = MarketplaceAccount(
        marketplace="Wildberries",
        name="Wildberries",
    )

    session.add_all(
        [
            product_a,
            product_b,
            ozon,
            wildberries,
        ]
    )
    session.flush()

    create_purchase(
        session,
        purchase_date=date(2026, 12, 1),
        items=[
            {
                "product_id": product_a.id,
                "quantity": 1,
                "unit_cost": Decimal("800.00"),
            }
        ],
    )

    create_purchase(
        session,
        purchase_date=date(2026, 12, 3),
        items=[
            {
                "product_id": product_a.id,
                "quantity": 3,
                "unit_cost": Decimal("1000.00"),
            }
        ],
    )

    create_purchase(
        session,
        purchase_date=date(2026, 12, 4),
        items=[
            {
                "product_id": product_b.id,
                "quantity": 5,
                "unit_cost": Decimal("600.00"),
            }
        ],
    )

    create_sale(
        session,
        marketplace_account_id=ozon.id,
        sale_date=date(2026, 12, 5),
        items=[
            {
                "product_id": product_a.id,
                "quantity": 2,
                "unit_price": Decimal("1500.00"),
            }
        ],
        expenses=[
            {"expense_type": "commission", "amount": "300.00"},
            {"expense_type": "logistics", "amount": "100.00"},
            {"expense_type": "advertising", "amount": "150.00"},
        ],
    )

    create_sale(
        session,
        marketplace_account_id=wildberries.id,
        sale_date=date(2026, 12, 6),
        items=[
            {
                "product_id": product_a.id,
                "quantity": 1,
                "unit_price": Decimal("1500.00"),
            }
        ],
        expenses=[
            {"expense_type": "commission", "amount": "150.00"},
            {"expense_type": "logistics", "amount": "50.00"},
            {"expense_type": "advertising", "amount": "100.00"},
        ],
    )

    create_sale(
        session,
        marketplace_account_id=ozon.id,
        sale_date=date(2026, 12, 7),
        items=[
            {
                "product_id": product_b.id,
                "quantity": 2,
                "unit_price": Decimal("1200.00"),
            }
        ],
        expenses=[
            {"expense_type": "commission", "amount": "240.00"},
            {"expense_type": "logistics", "amount": "120.00"},
            {"expense_type": "advertising", "amount": "80.00"},
        ],
    )

    session.flush()

    return {
        "product_a": product_a,
        "product_b": product_b,
        "ozon": ozon,
        "wildberries": wildberries,
    }


def test_dashboard_summary(session):
    """Проверяет общие финансовые показатели отчёта."""
    create_sample_data(session)

    report = get_dashboard_report(
        session,
        start_date=date(2026, 12, 1),
        end_date=date(2026, 12, 7),
    )

    summary = report["summary"]

    assert summary["revenue"] == Decimal("6900.00")
    assert summary["cogs"] == Decimal("4000.00")
    assert summary["gross_profit"] == Decimal("2900.00")
    assert summary["expenses"] == Decimal("1290.00")
    assert summary["profit"] == Decimal("1610.00")
    assert summary["margin_percent"] == pytest.approx(
        Decimal("23.3333333333")
    )
    assert summary["sales_count"] == 3
    assert summary["units_sold"] == 5


def test_dashboard_product_stats(session):
    """Проверяет финансовые показатели по отдельным товарам."""
    create_sample_data(session)

    report = get_dashboard_report(
        session,
        start_date=date(2026, 12, 1),
        end_date=date(2026, 12, 7),
    )

    products = {
        item["sku"]: item
        for item in report["products"]
    }

    product_a = products["REPORT-A"]
    product_b = products["REPORT-B"]

    assert product_a["quantity"] == 3
    assert product_a["revenue"] == Decimal("4500.00")
    assert product_a["cogs"] == Decimal("2800.00")
    assert product_a["gross_profit"] == Decimal("1700.00")

    assert product_b["quantity"] == 2
    assert product_b["revenue"] == Decimal("2400.00")
    assert product_b["cogs"] == Decimal("1200.00")
    assert product_b["gross_profit"] == Decimal("1200.00")


def test_dashboard_marketplace_stats(session):
    """Проверяет финансовые показатели по маркетплейсам."""
    create_sample_data(session)

    report = get_dashboard_report(
        session,
        start_date=date(2026, 12, 1),
        end_date=date(2026, 12, 7),
    )

    marketplaces = {
        item["marketplace"]: item
        for item in report["marketplaces"]
    }

    ozon = marketplaces["Ozon"]
    wildberries = marketplaces["Wildberries"]

    assert ozon["sales_count"] == 2
    assert ozon["revenue"] == Decimal("5400.00")
    assert ozon["cogs"] == Decimal("3000.00")
    assert ozon["expenses"] == Decimal("990.00")
    assert ozon["profit"] == Decimal("1410.00")

    assert wildberries["sales_count"] == 1
    assert wildberries["revenue"] == Decimal("1500.00")
    assert wildberries["cogs"] == Decimal("1000.00")
    assert wildberries["expenses"] == Decimal("300.00")
    assert wildberries["profit"] == Decimal("200.00")


def test_dashboard_inventory_balances(session):
    """Проверяет исторические и текущие складские остатки."""
    create_sample_data(session)

    report = get_dashboard_report(
        session,
        start_date=date(2026, 12, 1),
        end_date=date(2026, 12, 5),
    )

    inventory = report["inventory"]

    assert inventory["period_end_quantity"] == 7
    assert inventory["period_end_value"] == Decimal("5000.00")

    assert inventory["current_quantity"] == 4
    assert inventory["current_value"] == Decimal("2800.00")

    historical_products = {
        item["sku"]: item
        for item in inventory["period_end"]
    }

    assert historical_products["REPORT-A"]["quantity"] == 2
    assert historical_products["REPORT-A"]["value"] == Decimal("2000.00")

    assert historical_products["REPORT-B"]["quantity"] == 5
    assert historical_products["REPORT-B"]["value"] == Decimal("3000.00")


def test_dashboard_rejects_invalid_period(session):
    """Проверяет валидацию границ отчётного периода."""

    with pytest.raises(ValueError, match="Начало периода"):
        get_dashboard_report(
            session,
            start_date=date(2026, 12, 10),
            end_date=date(2026, 12, 1),
        )
