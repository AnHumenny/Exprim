from datetime import date
from decimal import Decimal

from sqlalchemy import select

from app.database.connection import SessionLocal
from app.models import MarketplaceAccount, Product, Purchase
from app.services.purchase_service import create_purchase
from app.services.sale_service import create_sale


def get_or_create_product(
    session,
    sku: str,
    name: str,
) -> Product:
    """Возвращает существующий товар или создаёт новый."""

    product = session.scalar(
        select(Product).where(Product.sku == sku)
    )

    if product is None:
        product = Product(
            sku=sku,
            name=name,
            category="Тестовая категория",
        )
        session.add(product)
        session.flush()

    return product


def get_or_create_marketplace(
    session,
    marketplace: str,
) -> MarketplaceAccount:
    """Возвращает существующий аккаунт или создаёт новый."""

    account = session.scalar(
        select(MarketplaceAccount).where(
            MarketplaceAccount.marketplace == marketplace,
        )
    )

    if account is None:
        account = MarketplaceAccount(
            marketplace=marketplace,
            name=f"{marketplace} — тестовый аккаунт",
        )
        session.add(account)
        session.flush()

    return account


def seed_database() -> None:
    """Заполняет базу демонстрационными данными."""

    with SessionLocal() as session:
        try:
            with session.begin():
                existing_purchase = session.scalar(
                    select(Purchase).where(
                        Purchase.supplier == "Тестовый поставщик EXPIM"
                    )
                )

                if existing_purchase is not None:
                    print("Демонстрационные данные уже существуют.")
                    return

                product_a = get_or_create_product(
                    session,
                    sku="TEST-A",
                    name="Товар А",
                )

                product_b = get_or_create_product(
                    session,
                    sku="TEST-B",
                    name="Товар Б",
                )

                ozon = get_or_create_marketplace(session, "Ozon")
                wildberries = get_or_create_marketplace(
                    session,
                    "Wildberries",
                )

                create_purchase(
                    session=session,
                    purchase_date=date(2026, 12, 1),
                    supplier="Тестовый поставщик EXPIM",
                    items=[
                        {
                            "product_id": product_a.id,
                            "quantity": 1,
                            "unit_cost": Decimal("800.00"),
                        },
                    ],
                )

                create_purchase(
                    session=session,
                    purchase_date=date(2026, 12, 3),
                    supplier="Тестовый поставщик EXPIM",
                    items=[
                        {
                            "product_id": product_a.id,
                            "quantity": 3,
                            "unit_cost": Decimal("1000.00"),
                        },
                    ],
                )

                create_purchase(
                    session=session,
                    purchase_date=date(2026, 12, 4),
                    supplier="Тестовый поставщик EXPIM",
                    items=[
                        {
                            "product_id": product_b.id,
                            "quantity": 5,
                            "unit_cost": Decimal("600.00"),
                        },
                    ],
                )

                create_sale(
                    session=session,
                    marketplace_account_id=ozon.id,
                    sale_date=date(2026, 12, 5),
                    external_id="EXPIM-OZON-001",
                    items=[
                        {
                            "product_id": product_a.id,
                            "quantity": 2,
                            "unit_price": Decimal("1500.00"),
                        },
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

                create_sale(
                    session=session,
                    marketplace_account_id=wildberries.id,
                    sale_date=date(2026, 12, 6),
                    external_id="EXPIM-WB-001",
                    items=[
                        {
                            "product_id": product_a.id,
                            "quantity": 1,
                            "unit_price": Decimal("1500.00"),
                        },
                    ],
                    expenses=[
                        {
                            "expense_type": "commission",
                            "amount": Decimal("150.00"),
                        },
                        {
                            "expense_type": "logistics",
                            "amount": Decimal("50.00"),
                        },
                        {
                            "expense_type": "advertising",
                            "amount": Decimal("100.00"),
                        },
                    ],
                )

                create_sale(
                    session=session,
                    marketplace_account_id=ozon.id,
                    sale_date=date(2026, 12, 7),
                    external_id="EXPIM-OZON-002",
                    items=[
                        {
                            "product_id": product_b.id,
                            "quantity": 2,
                            "unit_price": Decimal("1200.00"),
                        },
                    ],
                    expenses=[
                        {
                            "expense_type": "commission",
                            "amount": Decimal("240.00"),
                        },
                        {
                            "expense_type": "logistics",
                            "amount": Decimal("120.00"),
                        },
                        {
                            "expense_type": "advertising",
                            "amount": Decimal("80.00"),
                        },
                    ],
                )

            print("Демонстрационные данные успешно добавлены.")

        except Exception:
            session.rollback()
            raise


if __name__ == "__main__":
    seed_database()
