from datetime import datetime, time
from decimal import Decimal

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models import (
    InventoryLot,
    Purchase,
    PurchaseItem,
    Sale,
    SaleCostAllocation,
    SaleItem,
)


def recalculate_product_fifo(session: Session, product_id: int) -> dict:
    """Пересчитывает FIFO-списания и складские остатки товара."""

    purchase_rows = session.execute(
        select(PurchaseItem, Purchase)
        .join(Purchase, PurchaseItem.purchase_id == Purchase.id)
        .where(
            PurchaseItem.product_id == product_id,
            Purchase.status == "completed",
        )
    ).all()

    sale_rows = session.execute(
        select(SaleItem, Sale)
        .join(Sale, SaleItem.sale_id == Sale.id)
        .where(
            SaleItem.product_id == product_id,
            Sale.status == "completed",
        )
    ).all()

    sale_item_ids = [item.id for item, _ in sale_rows]

    if sale_item_ids:
        session.execute(
            delete(SaleCostAllocation).where(
                SaleCostAllocation.sale_item_id.in_(sale_item_ids)
            )
        )

    existing_lots = session.scalars(
        select(InventoryLot).where(
            InventoryLot.product_id == product_id
        )
    ).all()

    for lot in existing_lots:
        lot.remaining_quantity = 0

    lots_by_purchase_item = {
        lot.purchase_item_id: lot for lot in existing_lots
    }

    events = []

    for purchase_item, purchase in purchase_rows:
        lot = lots_by_purchase_item.get(purchase_item.id)

        if lot is None:
            lot = InventoryLot(
                product_id=product_id,
                purchase_item_id=purchase_item.id,
                initial_quantity=purchase_item.quantity,
                remaining_quantity=purchase_item.quantity,
                unit_cost=purchase_item.unit_cost,
                received_at=datetime.combine(
                    purchase.purchase_date,
                    time.min,
                ),
            )
            session.add(lot)
            lots_by_purchase_item[purchase_item.id] = lot
        else:
            lot.initial_quantity = purchase_item.quantity
            lot.remaining_quantity = purchase_item.quantity
            lot.unit_cost = purchase_item.unit_cost
            lot.received_at = datetime.combine(
                purchase.purchase_date,
                time.min,
            )

        events.append(
            (
                purchase.purchase_date,
                0,
                purchase_item.id,
                "purchase",
                lot,
            )
        )

    session.flush()

    for sale_item, sale in sale_rows:
        events.append(
            (
                sale.sale_date,
                1,
                sale_item.id,
                "sale",
                sale_item,
            )
        )

    events.sort(key=lambda event: event[:3])

    available_lots = []
    total_cogs = Decimal("0.00")

    for _, _, _, event_type, operation in events:
        if event_type == "purchase":
            available_lots.append(operation)
            continue

        sale_item = operation
        required_quantity = sale_item.quantity

        for lot in available_lots:
            if required_quantity == 0:
                break

            if lot.remaining_quantity <= 0:
                continue

            allocated_quantity = min(
                required_quantity,
                lot.remaining_quantity,
            )

            allocation = SaleCostAllocation(
                sale_item_id=sale_item.id,
                inventory_lot_id=lot.id,
                quantity=allocated_quantity,
                unit_cost=lot.unit_cost,
            )

            session.add(allocation)

            lot.remaining_quantity -= allocated_quantity
            required_quantity -= allocated_quantity

            total_cogs += (
                Decimal(allocated_quantity) * lot.unit_cost
            )

        if required_quantity > 0:
            raise ValueError(
                f"Недостаточно товара с ID {product_id} "
                f"для продажи с ID {sale_item.id}. "
                f"Не хватает: {required_quantity} шт."
            )

    session.flush()

    remaining_quantity = sum(
        lot.remaining_quantity for lot in available_lots
    )

    remaining_value = sum(
        (
            Decimal(lot.remaining_quantity) * lot.unit_cost
            for lot in available_lots
        ),
        Decimal("0.00"),
    )

    return {
        "product_id": product_id,
        "remaining_quantity": remaining_quantity,
        "remaining_value": remaining_value,
        "total_cogs": total_cogs,
    }
