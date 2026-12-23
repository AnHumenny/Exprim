import pandas as pd
import streamlit as st
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models import Purchase, PurchaseItem, Sale, SaleItem


def get_purchase_rows(
    session: Session,
    start_date,
    end_date,
) -> list[dict]:
    """Получает позиции поступлений за выбранный период."""

    purchases = session.scalars(
        select(Purchase)
        .options(
            selectinload(Purchase.items).selectinload(
                PurchaseItem.product
            )
        )
        .where(
            Purchase.status == "completed",
            Purchase.purchase_date >= start_date,
            Purchase.purchase_date <= end_date,
        )
        .order_by(Purchase.purchase_date.desc())
    ).all()

    rows = []

    for purchase in purchases:
        for item in purchase.items:
            rows.append(
                {
                    "Дата": purchase.purchase_date,
                    "Поставщик": purchase.supplier or "Не указан",
                    "Артикул": item.product.sku,
                    "Товар": item.product.name,
                    "Количество, шт.": item.quantity,
                    "Цена за шт., ₽": float(item.unit_cost),
                    "Сумма, ₽": float(item.unit_cost * item.quantity),
                }
            )

    return rows


def get_sale_rows(
    session: Session,
    start_date,
    end_date,
) -> list[dict]:
    """Получает продажи с себестоимостью и расходами за период."""

    sales = session.scalars(
        select(Sale)
        .options(
            selectinload(Sale.account),
            selectinload(Sale.items).selectinload(
                SaleItem.product
            ),
            selectinload(Sale.items).selectinload(
                SaleItem.cost_allocations
            ),
            selectinload(Sale.expenses),
        )
        .where(
            Sale.status == "completed",
            Sale.sale_date >= start_date,
            Sale.sale_date <= end_date,
        )
        .order_by(Sale.sale_date.desc())
    ).all()

    rows = []

    for sale in sales:
        revenue = 0
        cogs = 0
        item_descriptions = []

        for item in sale.items:
            item_revenue = item.quantity * item.unit_price
            item_cogs = sum(
                (
                    allocation.quantity * allocation.unit_cost
                    for allocation in item.cost_allocations
                ),
                start=0,
            )

            revenue += item_revenue
            cogs += item_cogs

            item_descriptions.append(
                f"{item.product.name}: {item.quantity} шт."
            )

        expenses = sum(
            (expense.amount for expense in sale.expenses),
            start=0,
        )

        rows.append(
            {
                "Дата": sale.sale_date,
                "Маркетплейс": sale.account.marketplace,
                "Внешний ID": sale.external_id or "—",
                "Товары": ", ".join(item_descriptions),
                "Выручка, ₽": float(revenue),
                "Себестоимость, ₽": float(cogs),
                "Расходы, ₽": float(expenses),
                "Прибыль, ₽": float(revenue - cogs - expenses),
            }
        )

    return rows


def render_purchase_journal(
    session: Session,
    start_date,
    end_date,
) -> None:
    """Отображает журнал поступлений."""

    st.subheader("Журнал поступлений")

    rows = get_purchase_rows(session, start_date, end_date)

    if not rows:
        st.info("За выбранный период поступлений нет.")
        return

    dataframe = pd.DataFrame(rows)

    st.dataframe(
        dataframe,
        use_container_width=True,
        hide_index=True,
    )

    total_quantity = dataframe["Количество, шт."].sum()
    total_amount = dataframe["Сумма, ₽"].sum()

    columns = st.columns(2)

    columns[0].metric(
        "Поступило товаров",
        f"{total_quantity} шт.",
    )

    columns[1].metric(
        "Сумма поступлений",
        f"{total_amount:,.2f} ₽".replace(",", " "),
    )


def render_sale_journal(
    session: Session,
    start_date,
    end_date,
) -> None:
    """Отображает журнал продаж."""

    st.subheader("Журнал продаж")

    rows = get_sale_rows(session, start_date, end_date)

    if not rows:
        st.info("За выбранный период продаж нет.")
        return

    dataframe = pd.DataFrame(rows)

    st.dataframe(
        dataframe,
        use_container_width=True,
        hide_index=True,
    )

    columns = st.columns(3)

    columns[0].metric(
        "Выручка",
        f'{dataframe["Выручка, ₽"].sum():,.2f} ₽'.replace(",", " "),
    )

    columns[1].metric(
        "Расходы",
        f'{dataframe["Расходы, ₽"].sum():,.2f} ₽'.replace(",", " "),
    )

    columns[2].metric(
        "Прибыль",
        f'{dataframe["Прибыль, ₽"].sum():,.2f} ₽'.replace(",", " "),
    )


def render_operations(
    session: Session,
    start_date,
    end_date,
) -> None:
    """Отображает журналы поступлений и продаж."""

    st.header("Операции")

    purchase_tab, sale_tab = st.tabs(
        [
            "Поступления",
            "Продажи",
        ]
    )

    with purchase_tab:
        render_purchase_journal(
            session,
            start_date,
            end_date,
        )

    with sale_tab:
        render_sale_journal(
            session,
            start_date,
            end_date,
        )
