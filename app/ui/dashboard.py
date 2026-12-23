from datetime import date
from decimal import Decimal

import pandas as pd
import plotly.express as px
import streamlit as st
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Purchase, Sale
from app.services.report_service import get_dashboard_report
from app.ui.forms import render_forms
from app.ui.operations import render_operations


def format_money(value: Decimal | int | float) -> str:
    """Форматирует денежное значение в рублях."""
    return f"{value:,.2f} ₽".replace(",", " ")


def format_percent(value: Decimal | int | float) -> str:
    """Форматирует процентное значение."""
    return f"{value:.2f}%"


def get_default_period(session: Session) -> tuple[date, date]:
    """Определяет начальную и конечную даты демонстрационных данных."""

    purchase_min = session.scalar(
        select(func.min(Purchase.purchase_date)).where(
            Purchase.status == "completed"
        )
    )

    sale_min = session.scalar(
        select(func.min(Sale.sale_date)).where(
            Sale.status == "completed"
        )
    )

    purchase_max = session.scalar(
        select(func.max(Purchase.purchase_date)).where(
            Purchase.status == "completed"
        )
    )

    sale_max = session.scalar(
        select(func.max(Sale.sale_date)).where(
            Sale.status == "completed"
        )
    )

    start_dates = [
        value for value in (purchase_min, sale_min)
        if value is not None
    ]

    end_dates = [
        value for value in (purchase_max, sale_max)
        if value is not None
    ]

    if not start_dates or not end_dates:
        today = date.today()
        return today.replace(day=1), today

    return min(start_dates), max(end_dates)


def render_summary(summary: dict) -> None:
    """Отображает основные финансовые показатели."""

    st.subheader("Финансовые показатели")

    columns = st.columns(4)

    columns[0].metric(
        "Выручка",
        format_money(summary["revenue"]),
    )

    columns[1].metric(
        "Себестоимость",
        format_money(summary["cogs"]),
    )

    columns[2].metric(
        "Расходы",
        format_money(summary["expenses"]),
    )

    columns[3].metric(
        "Прибыль",
        format_money(summary["profit"]),
    )

    columns = st.columns(4)

    columns[0].metric(
        "Валовая прибыль",
        format_money(summary["gross_profit"]),
    )

    columns[1].metric(
        "Маржинальность",
        format_percent(summary["margin_percent"]),
    )

    columns[2].metric(
        "Количество продаж",
        summary["sales_count"],
    )

    columns[3].metric(
        "Продано единиц",
        summary["units_sold"],
    )


def render_marketplace_stats(marketplaces: list[dict]) -> None:
    """Отображает показатели продаж по маркетплейсам."""

    st.subheader("Продажи по маркетплейсам")

    if not marketplaces:
        st.info("За выбранный период продаж нет.")
        return

    dataframe = pd.DataFrame(marketplaces)

    display_dataframe = dataframe[
        [
            "marketplace",
            "sales_count",
            "revenue",
            "cogs",
            "expenses",
            "profit",
            "margin_percent",
        ]
    ].copy()

    display_dataframe.columns = [
        "Маркетплейс",
        "Количество продаж",
        "Выручка",
        "Себестоимость",
        "Расходы",
        "Прибыль",
        "Маржинальность, %",
    ]

    for column in (
        "Выручка",
        "Себестоимость",
        "Расходы",
        "Прибыль",
        "Маржинальность, %",
    ):
        display_dataframe[column] = display_dataframe[column].astype(float)

    st.dataframe(
        display_dataframe,
        use_container_width=True,
        hide_index=True,
    )

    chart_dataframe = dataframe.copy()
    chart_dataframe["revenue"] = chart_dataframe["revenue"].astype(float)
    chart_dataframe["profit"] = chart_dataframe["profit"].astype(float)

    chart = px.bar(
        chart_dataframe,
        x="marketplace",
        y=["revenue", "profit"],
        barmode="group",
        labels={
            "marketplace": "Маркетплейс",
            "value": "Сумма, ₽",
            "variable": "Показатель",
        },
        title="Выручка и прибыль",
    )

    chart.for_each_trace(
        lambda trace: trace.update(
            name={
                "revenue": "Выручка",
                "profit": "Прибыль",
            }.get(trace.name, trace.name)
        )
    )

    st.plotly_chart(chart, use_container_width=True)


def render_product_stats(products: list[dict]) -> None:
    """Отображает показатели продаж по товарам."""

    st.subheader("Аналитика по товарам")

    if not products:
        st.info("За выбранный период продаж нет.")
        return

    dataframe = pd.DataFrame(products)

    display_dataframe = dataframe[
        [
            "sku",
            "name",
            "quantity",
            "revenue",
            "cogs",
            "gross_profit",
            "margin_percent",
        ]
    ].copy()

    display_dataframe.columns = [
        "Артикул",
        "Товар",
        "Продано, шт.",
        "Выручка",
        "Себестоимость",
        "Валовая прибыль",
        "Валовая маржа, %",
    ]

    for column in (
        "Выручка",
        "Себестоимость",
        "Валовая прибыль",
        "Валовая маржа, %",
    ):
        display_dataframe[column] = display_dataframe[column].astype(float)

    st.dataframe(
        display_dataframe,
        use_container_width=True,
        hide_index=True,
    )

    chart_dataframe = dataframe.copy()
    chart_dataframe["revenue"] = chart_dataframe["revenue"].astype(float)

    chart = px.bar(
        chart_dataframe,
        x="name",
        y="revenue",
        labels={
            "name": "Товар",
            "revenue": "Выручка, ₽",
        },
        title="Выручка по товарам",
    )

    st.plotly_chart(chart, use_container_width=True)


def render_inventory(inventory: dict) -> None:
    """Отображает складские остатки на конец периода и сейчас."""

    st.subheader("Складские остатки")

    columns = st.columns(4)

    columns[0].metric(
        "Остаток на конец периода",
        f'{inventory["period_end_quantity"]} шт.',
    )

    columns[1].metric(
        "Стоимость на конец периода",
        format_money(inventory["period_end_value"]),
    )

    columns[2].metric(
        "Текущий остаток",
        f'{inventory["current_quantity"]} шт.',
    )

    columns[3].metric(
        "Текущая стоимость",
        format_money(inventory["current_value"]),
    )

    inventory_tabs = st.tabs(
        [
            "На конец периода",
            "Текущие остатки",
        ]
    )

    for tab, key in zip(
        inventory_tabs,
        ("period_end", "current"),
    ):
        with tab:
            rows = inventory[key]

            if not rows:
                st.info("Складских остатков нет.")
                continue

            dataframe = pd.DataFrame(rows)

            display_dataframe = dataframe[
                [
                    "sku",
                    "name",
                    "quantity",
                    "value",
                ]
            ].copy()

            display_dataframe.columns = [
                "Артикул",
                "Товар",
                "Количество, шт.",
                "Стоимость",
            ]

            display_dataframe["Стоимость"] = (
                display_dataframe["Стоимость"].astype(float)
            )

            st.dataframe(
                display_dataframe,
                use_container_width=True,
                hide_index=True,
            )


def render_dashboard(session: Session) -> None:
    """Отображает главную панель управленческой аналитики."""

    st.title("EXPIM")
    st.caption("Управленческая аналитика и контроль бизнеса")

    with st.expander("Добавить операцию", expanded=False):
        render_forms(session)

    st.divider()

    default_start, default_end = get_default_period(session)

    selected_period = st.date_input(
        "Период отчёта",
        value=(default_start, default_end),
        format="DD.MM.YYYY",
    )

    if not isinstance(selected_period, (tuple, list)):
        st.info("Выберите начало и окончание периода.")
        return

    if len(selected_period) != 2:
        st.info("Выберите начало и окончание периода.")
        return

    start_date, end_date = selected_period

    if start_date > end_date:
        st.error("Начало периода не может быть позже его окончания.")
        return

    report = get_dashboard_report(
        session=session,
        start_date=start_date,
        end_date=end_date,
    )

    st.caption(
        f"Отчёт за период: {start_date:%d.%m.%Y} — "
        f"{end_date:%d.%m.%Y}"
    )

    render_summary(report["summary"])

    st.divider()

    render_marketplace_stats(report["marketplaces"])

    st.divider()

    render_product_stats(report["products"])

    st.divider()

    render_inventory(report["inventory"])

    st.divider()

    render_operations(
        session,
        start_date,
        end_date,
    )
