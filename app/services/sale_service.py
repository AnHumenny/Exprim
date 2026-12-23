from datetime import date
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    Expense,
    MarketplaceAccount,
    Product,
    Sale,
    SaleItem,
)
from app.services.inventory_service import recalculate_product_fifo


def create_sale(
    session: Session,
    marketplace_account_id: int,
    sale_date: date,
    items: list[dict],
    expenses: list[dict] | None = None,
    external_id: str | None = None,
) -> Sale:
    """Создаёт продажу, регистрирует расходы и пересчитывает FIFO."""

    if not items:
        raise ValueError("Продажа должна содержать хотя бы одну позицию.")

    account = session.get(MarketplaceAccount, marketplace_account_id)

    if account is None:
        raise ValueError(
            f"Аккаунт маркетплейса с ID {marketplace_account_id} не найден."
        )

    product_ids = {item["product_id"] for item in items}

    products = session.scalars(
        select(Product).where(Product.id.in_(product_ids))
    ).all()

    existing_product_ids = {product.id for product in products}
    missing_product_ids = product_ids - existing_product_ids

    if missing_product_ids:
        raise ValueError(
            f"Товары не найдены: {sorted(missing_product_ids)}"
        )

    for item in items:
        if item["quantity"] <= 0:
            raise ValueError("Количество товара должно быть больше нуля.")

        if Decimal(str(item["unit_price"])) < 0:
            raise ValueError("Цена продажи не может быть отрицательной.")

    for expense in expenses or []:
        if not expense.get("expense_type"):
            raise ValueError("Необходимо указать тип расхода.")

        if Decimal(str(expense["amount"])) < 0:
            raise ValueError("Сумма расхода не может быть отрицательной.")

    if external_id is not None:
        existing_sale = session.scalar(
            select(Sale).where(
                Sale.marketplace_account_id == marketplace_account_id,
                Sale.external_id == external_id,
            )
        )

        if existing_sale is not None:
            raise ValueError(
                f"Продажа с внешним ID {external_id} уже существует."
            )

    sale = Sale(
        marketplace_account_id=marketplace_account_id,
        sale_date=sale_date,
        external_id=external_id,
        status="completed",
    )

    session.add(sale)
    session.flush()

    for item in items:
        sale_item = SaleItem(
            sale_id=sale.id,
            product_id=item["product_id"],
            quantity=item["quantity"],
            unit_price=Decimal(str(item["unit_price"])),
        )
        session.add(sale_item)

    for expense in expenses or []:
        sale_expense = Expense(
            sale_id=sale.id,
            expense_type=expense["expense_type"],
            amount=Decimal(str(expense["amount"])),
            description=expense.get("description"),
        )
        session.add(sale_expense)

    session.flush()

    for product_id in product_ids:
        recalculate_product_fifo(session, product_id)

    session.flush()

    return sale
