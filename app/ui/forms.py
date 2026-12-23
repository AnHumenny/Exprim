from datetime import date
from decimal import Decimal

import streamlit as st
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.models import MarketplaceAccount, Product
from app.services.purchase_service import create_purchase
from app.services.sale_service import create_sale


def get_product_options(session: Session) -> dict[str, int]:
    """Возвращает список доступных товаров для выбора в формах."""

    products = session.scalars(
        select(Product)
        .where(Product.is_active.is_(True))
        .order_by(Product.name)
    ).all()

    return {
        f"{product.sku} — {product.name}": product.id
        for product in products
    }


def get_marketplace_options(session: Session) -> dict[str, int]:
    """Возвращает список аккаунтов маркетплейсов для выбора."""

    accounts = session.scalars(
        select(MarketplaceAccount).order_by(
            MarketplaceAccount.marketplace,
            MarketplaceAccount.name,
        )
    ).all()

    return {
        f"{account.marketplace} — {account.name}": account.id
        for account in accounts
    }


def render_purchase_form(
    session: Session,
    product_options: dict[str, int],
) -> None:
    """Отображает форму добавления поступления товара."""

    st.subheader("Новое поступление")

    with st.form("purchase_form"):
        purchase_date = st.date_input(
            "Дата поступления",
            value=date.today(),
            format="DD.MM.YYYY",
        )

        supplier = st.text_input("Поставщик")

        selected_product = st.selectbox(
            "Товар",
            options=list(product_options),
        )

        columns = st.columns(2)

        quantity = columns[0].number_input(
            "Количество, шт.",
            min_value=1,
            value=1,
            step=1,
        )

        unit_cost = columns[1].number_input(
            "Закупочная цена, ₽",
            min_value=0.0,
            value=0.0,
            step=10.0,
            format="%.2f",
        )

        submitted = st.form_submit_button(
            "Добавить поступление",
            use_container_width=True,
        )

    if not submitted:
        return

    try:
        create_purchase(
            session=session,
            purchase_date=purchase_date,
            supplier=supplier.strip() or None,
            items=[
                {
                    "product_id": product_options[selected_product],
                    "quantity": quantity,
                    "unit_cost": Decimal(str(unit_cost)),
                }
            ],
        )

        session.commit()
        st.success("Поступление успешно добавлено.")
        st.rerun()

    except (ValueError, SQLAlchemyError) as exc:
        session.rollback()
        st.error(f"Не удалось добавить поступление: {exc}")


def render_sale_form(
    session: Session,
    product_options: dict[str, int],
    marketplace_options: dict[str, int],
) -> None:
    """Отображает форму добавления продажи и расходов."""

    st.subheader("Новая продажа")

    with st.form("sale_form"):
        sale_date = st.date_input(
            "Дата продажи",
            value=date.today(),
            format="DD.MM.YYYY",
        )

        selected_marketplace = st.selectbox(
            "Маркетплейс",
            options=list(marketplace_options),
        )

        selected_product = st.selectbox(
            "Товар",
            options=list(product_options),
        )

        columns = st.columns(2)

        quantity = columns[0].number_input(
            "Количество, шт.",
            min_value=1,
            value=1,
            step=1,
        )

        unit_price = columns[1].number_input(
            "Цена продажи за единицу, ₽",
            min_value=0.0,
            value=0.0,
            step=10.0,
            format="%.2f",
        )

        external_id = st.text_input(
            "Внешний ID продажи",
            help="Необязательный идентификатор для защиты от повторной загрузки.",
        )

        st.markdown("**Расходы по продаже**")

        columns = st.columns(3)

        commission = columns[0].number_input(
            "Комиссия, ₽",
            min_value=0.0,
            value=0.0,
            step=10.0,
            format="%.2f",
        )

        logistics = columns[1].number_input(
            "Логистика, ₽",
            min_value=0.0,
            value=0.0,
            step=10.0,
            format="%.2f",
        )

        advertising = columns[2].number_input(
            "Реклама, ₽",
            min_value=0.0,
            value=0.0,
            step=10.0,
            format="%.2f",
        )

        submitted = st.form_submit_button(
            "Добавить продажу",
            use_container_width=True,
        )

    if not submitted:
        return

    expenses = [
        {
            "expense_type": "commission",
            "amount": Decimal(str(commission)),
        },
        {
            "expense_type": "logistics",
            "amount": Decimal(str(logistics)),
        },
        {
            "expense_type": "advertising",
            "amount": Decimal(str(advertising)),
        },
    ]

    expenses = [
        expense
        for expense in expenses
        if expense["amount"] > 0
    ]

    try:
        create_sale(
            session=session,
            marketplace_account_id=marketplace_options[
                selected_marketplace
            ],
            sale_date=sale_date,
            external_id=external_id.strip() or None,
            items=[
                {
                    "product_id": product_options[selected_product],
                    "quantity": quantity,
                    "unit_price": Decimal(str(unit_price)),
                }
            ],
            expenses=expenses,
        )

        session.commit()
        st.success("Продажа успешно добавлена.")
        st.rerun()

    except (ValueError, SQLAlchemyError) as exc:
        session.rollback()
        st.error(f"Не удалось добавить продажу: {exc}")


def render_forms(session: Session) -> None:
    """Отображает формы добавления поступлений и продаж."""

    product_options = get_product_options(session)
    marketplace_options = get_marketplace_options(session)

    purchase_tab, sale_tab = st.tabs(
        [
            "Поступление",
            "Продажа",
        ]
    )

    with purchase_tab:
        if not product_options:
            st.warning("Сначала добавьте товары в каталог.")
        else:
            render_purchase_form(
                session,
                product_options,
            )

    with sale_tab:
        if not product_options:
            st.warning("Сначала добавьте товары в каталог.")
        elif not marketplace_options:
            st.warning("Сначала настройте аккаунты маркетплейсов.")
        else:
            render_sale_form(
                session,
                product_options,
                marketplace_options,
            )
