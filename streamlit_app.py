import streamlit as st

from app.database.connection import Base, SessionLocal, engine
from app import models
from app.ui.dashboard import render_dashboard


def main() -> None:
    """Инициализирует базу данных и запускает приложение."""

    st.set_page_config(
        page_title="EXPIM — Управленческая аналитика",
        page_icon="📊",
        layout="wide",
    )

    Base.metadata.create_all(bind=engine)

    with SessionLocal() as session:
        try:
            render_dashboard(session)
        except Exception as exc:
            st.error(f"Не удалось загрузить данные: {exc}")


if __name__ == "__main__":
    main()
