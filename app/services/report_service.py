from datetime import date
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import (
    Expense,
    InventoryLot,
    MarketplaceAccount,
    Product,
    Purchase,
    PurchaseItem,
    Sale,
    SaleCostAllocation,
    SaleItem,
)


ZERO = Decimal("0.00")


def _decimal(value) -> Decimal:
    """Преобразует значение SQL-агрегации в Decimal."""
    return Decimal(str(value or 0))


def _get_sales_filter(start_date: date, end_date: date):
    """Возвращает условия отбора завершённых продаж за период."""
    return (
        Sale.status == "completed",
        Sale.sale_date >= start_date,
        Sale.sale_date <= end_date,
    )


def _get_summary(
    session: Session,
    start_date: date,
    end_date: date,
) -> dict:
    """Рассчитывает общие финансовые и количественные показатели."""

    filters = _get_sales_filter(start_date, end_date)

    revenue = session.scalar(
        select(
            func.coalesce(
                func.sum(SaleItem.quantity * SaleItem.unit_price),
                0,
            )
        )
        .join(Sale, SaleItem.sale_id == Sale.id)
        .where(*filters)
    )

    cogs = session.scalar(
        select(
            func.coalesce(
                func.sum(
                    SaleCostAllocation.quantity
                    * SaleCostAllocation.unit_cost
                ),
                0,
            )
        )
        .join(
            SaleItem,
            SaleCostAllocation.sale_item_id == SaleItem.id,
        )
        .join(Sale, SaleItem.sale_id == Sale.id)
        .where(*filters)
    )

    expenses = session.scalar(
        select(func.coalesce(func.sum(Expense.amount), 0))
        .join(Sale, Expense.sale_id == Sale.id)
        .where(*filters)
    )

    sales_count = session.scalar(
        select(func.count(Sale.id)).where(*filters)
    )

    units_sold = session.scalar(
        select(
            func.coalesce(func.sum(SaleItem.quantity), 0)
        )
        .join(Sale, SaleItem.sale_id == Sale.id)
        .where(*filters)
    )

    revenue = _decimal(revenue)
    cogs = _decimal(cogs)
    expenses = _decimal(expenses)

    gross_profit = revenue - cogs
    profit = gross_profit - expenses
    margin = (
        profit / revenue * Decimal("100")
        if revenue > ZERO
        else ZERO
    )

    return {
        "revenue": revenue,
        "cogs": cogs,
        "gross_profit": gross_profit,
        "expenses": expenses,
        "profit": profit,
        "margin_percent": margin,
        "sales_count": sales_count or 0,
        "units_sold": units_sold or 0,
    }


def _get_product_stats(
    session: Session,
    start_date: date,
    end_date: date,
) -> list[dict]:
    """Рассчитывает выручку и валовую прибыль по товарам."""

    filters = _get_sales_filter(start_date, end_date)

    cogs_subquery = (
        select(
            SaleCostAllocation.sale_item_id.label("sale_item_id"),
            func.sum(
                SaleCostAllocation.quantity
                * SaleCostAllocation.unit_cost
            ).label("cogs"),
        )
        .group_by(SaleCostAllocation.sale_item_id)
        .subquery()
    )

    rows = session.execute(
        select(
            Product.id,
            Product.sku,
            Product.name,
            func.sum(SaleItem.quantity).label("quantity"),
            func.sum(
                SaleItem.quantity * SaleItem.unit_price
            ).label("revenue"),
            func.sum(
                func.coalesce(cogs_subquery.c.cogs, 0)
            ).label("cogs"),
        )
        .join(SaleItem, SaleItem.product_id == Product.id)
        .join(Sale, SaleItem.sale_id == Sale.id)
        .outerjoin(
            cogs_subquery,
            cogs_subquery.c.sale_item_id == SaleItem.id,
        )
        .where(*filters)
        .group_by(Product.id, Product.sku, Product.name)
        .order_by(func.sum(SaleItem.quantity * SaleItem.unit_price).desc())
    ).all()

    result = []

    for row in rows:
        revenue = _decimal(row.revenue)
        cogs = _decimal(row.cogs)
        gross_profit = revenue - cogs

        margin = (
            gross_profit / revenue * Decimal("100")
            if revenue > ZERO
            else ZERO
        )

        result.append(
            {
                "product_id": row.id,
                "sku": row.sku,
                "name": row.name,
                "quantity": row.quantity,
                "revenue": revenue,
                "cogs": cogs,
                "gross_profit": gross_profit,
                "margin_percent": margin,
            }
        )

    return result


def _get_marketplace_stats(
    session: Session,
    start_date: date,
    end_date: date,
) -> list[dict]:
    """Рассчитывает финансовые показатели по маркетплейсам."""

    filters = _get_sales_filter(start_date, end_date)

    cogs_subquery = (
        select(
            SaleCostAllocation.sale_item_id.label("sale_item_id"),
            func.sum(
                SaleCostAllocation.quantity
                * SaleCostAllocation.unit_cost
            ).label("cogs"),
        )
        .group_by(SaleCostAllocation.sale_item_id)
        .subquery()
    )

    sales_rows = session.execute(
        select(
            MarketplaceAccount.id,
            MarketplaceAccount.marketplace,
            func.count(func.distinct(Sale.id)).label("sales_count"),
            func.coalesce(
                func.sum(SaleItem.quantity * SaleItem.unit_price),
                0,
            ).label("revenue"),
            func.coalesce(
                func.sum(cogs_subquery.c.cogs),
                0,
            ).label("cogs"),
        )
        .join(
            Sale,
            Sale.marketplace_account_id == MarketplaceAccount.id,
        )
        .join(SaleItem, SaleItem.sale_id == Sale.id)
        .outerjoin(
            cogs_subquery,
            cogs_subquery.c.sale_item_id == SaleItem.id,
        )
        .where(*filters)
        .group_by(
            MarketplaceAccount.id,
            MarketplaceAccount.marketplace,
        )
    ).all()

    expense_rows = session.execute(
        select(
            Sale.marketplace_account_id,
            func.sum(Expense.amount).label("expenses"),
        )
        .join(Expense, Expense.sale_id == Sale.id)
        .where(*filters)
        .group_by(Sale.marketplace_account_id)
    ).all()

    expenses_by_account = {
        row.marketplace_account_id: _decimal(row.expenses)
        for row in expense_rows
    }

    result = []

    for row in sales_rows:
        revenue = _decimal(row.revenue)
        cogs = _decimal(row.cogs)
        expenses = expenses_by_account.get(row.id, ZERO)
        gross_profit = revenue - cogs
        profit = gross_profit - expenses

        margin = (
            profit / revenue * Decimal("100")
            if revenue > ZERO
            else ZERO
        )

        result.append(
            {
                "marketplace_account_id": row.id,
                "marketplace": row.marketplace,
                "sales_count": row.sales_count,
                "revenue": revenue,
                "cogs": cogs,
                "expenses": expenses,
                "gross_profit": gross_profit,
                "profit": profit,
                "margin_percent": margin,
            }
        )

    return result


def _get_inventory(
    session: Session,
    end_date: date,
) -> dict:
    """Рассчитывает остатки на конец периода и на текущий момент."""

    allocated_subquery = (
        select(
            SaleCostAllocation.inventory_lot_id.label("lot_id"),
            func.sum(SaleCostAllocation.quantity).label("quantity"),
        )
        .join(
            SaleItem,
            SaleCostAllocation.sale_item_id == SaleItem.id,
        )
        .join(Sale, SaleItem.sale_id == Sale.id)
        .where(
            Sale.status == "completed",
            Sale.sale_date <= end_date,
        )
        .group_by(SaleCostAllocation.inventory_lot_id)
        .subquery()
    )

    historical_rows = session.execute(
        select(
            Product.id,
            Product.sku,
            Product.name,
            func.sum(
                PurchaseItem.quantity
                - func.coalesce(allocated_subquery.c.quantity, 0)
            ).label("quantity"),
            func.sum(
                (
                    PurchaseItem.quantity
                    - func.coalesce(allocated_subquery.c.quantity, 0)
                )
                * PurchaseItem.unit_cost
            ).label("value"),
        )
        .join(InventoryLot, InventoryLot.product_id == Product.id)
        .join(
            PurchaseItem,
            InventoryLot.purchase_item_id == PurchaseItem.id,
        )
        .join(Purchase, PurchaseItem.purchase_id == Purchase.id)
        .outerjoin(
            allocated_subquery,
            allocated_subquery.c.lot_id == InventoryLot.id,
        )
        .where(
            Purchase.status == "completed",
            Purchase.purchase_date <= end_date,
        )
        .group_by(Product.id, Product.sku, Product.name)
        .order_by(Product.name)
    ).all()

    current_rows = session.execute(
        select(
            Product.id,
            Product.sku,
            Product.name,
            func.sum(InventoryLot.remaining_quantity).label("quantity"),
            func.sum(
                InventoryLot.remaining_quantity * InventoryLot.unit_cost
            ).label("value"),
        )
        .join(InventoryLot, InventoryLot.product_id == Product.id)
        .group_by(Product.id, Product.sku, Product.name)
        .order_by(Product.name)
    ).all()

    historical = [
        {
            "product_id": row.id,
            "sku": row.sku,
            "name": row.name,
            "quantity": row.quantity or 0,
            "value": _decimal(row.value),
        }
        for row in historical_rows
    ]

    current = [
        {
            "product_id": row.id,
            "sku": row.sku,
            "name": row.name,
            "quantity": row.quantity or 0,
            "value": _decimal(row.value),
        }
        for row in current_rows
    ]

    return {
        "period_end": historical,
        "current": current,
        "period_end_quantity": sum(
            item["quantity"] for item in historical
        ),
        "period_end_value": sum(
            (item["value"] for item in historical),
            ZERO,
        ),
        "current_quantity": sum(
            item["quantity"] for item in current
        ),
        "current_value": sum(
            (item["value"] for item in current),
            ZERO,
        ),
    }


def get_dashboard_report(
    session: Session,
    start_date: date,
    end_date: date,
) -> dict:
    """Формирует сводный управленческий отчёт за выбранный период."""

    if start_date > end_date:
        raise ValueError("Начало периода не может быть позже его окончания.")

    return {
        "period": {
            "start_date": start_date,
            "end_date": end_date,
        },
        "summary": _get_summary(session, start_date, end_date),
        "products": _get_product_stats(session, start_date, end_date),
        "marketplaces": _get_marketplace_stats(
            session,
            start_date,
            end_date,
        ),
        "inventory": _get_inventory(session, end_date),
    }
