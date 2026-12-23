from datetime import date
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Product, Purchase, PurchaseItem
from app.services.inventory_service import recalculate_product_fifo


def create_purchase(
    session: Session,
    purchase_date: date,
    items: list[dict],
    supplier: str | None = None,
) -> Purchase:
    """Создаёт поступление и пересчитывает складские остатки по FIFO."""

    if not items:
        raise ValueError("Поступление должно содержать хотя бы одну позицию.")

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
        quantity = item["quantity"]
        unit_cost = Decimal(str(item["unit_cost"]))

        if quantity <= 0:
            raise ValueError("Количество товара должно быть больше нуля.")

        if unit_cost < 0:
            raise ValueError("Закупочная стоимость не может быть отрицательной.")

    purchase = Purchase(
        purchase_date=purchase_date,
        supplier=supplier,
        status="completed",
    )

    session.add(purchase)
    session.flush()

    for item in items:
        purchase_item = PurchaseItem(
            purchase_id=purchase.id,
            product_id=item["product_id"],
            quantity=item["quantity"],
            unit_cost=Decimal(str(item["unit_cost"])),
        )
        session.add(purchase_item)

    session.flush()

    for product_id in product_ids:
        recalculate_product_fifo(session, product_id)

    session.flush()

    return purchase
