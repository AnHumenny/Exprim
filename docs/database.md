# Структура базы данных EXPIM

## 1. Общая схема

Для прототипа используется SQLite и SQLAlchemy ORM.

База данных разделена на логические группы сущностей:

- Каталог товаров.
- Интеграции с маркетплейсами.
- Поступления и складской учёт.
- Продажи и распределение себестоимости.
- Финансовые расходы.

## 2. ER-диаграмма

```mermaid
erDiagram
    PRODUCT ||--o{ PURCHASE_ITEM : contains
    PURCHASE ||--|{ PURCHASE_ITEM : includes
    PURCHASE_ITEM ||--o| INVENTORY_LOT : creates

    PRODUCT ||--o{ SALE_ITEM : sold_as
    MARKETPLACE_ACCOUNT ||--o{ SALE : receives
    SALE ||--|{ SALE_ITEM : includes

    SALE_ITEM ||--o{ SALE_COST_ALLOCATION : allocates
    INVENTORY_LOT ||--o{ SALE_COST_ALLOCATION : consumed_from

    SALE ||--o{ EXPENSE : has

    PRODUCT ||--o{ MARKETPLACE_PRODUCT : mapped_to
    MARKETPLACE_ACCOUNT ||--o{ MARKETPLACE_PRODUCT : contains

    PRODUCT {
        int id PK
        string sku UK
        string name
        string category
        bool is_active
        datetime created_at
    }

    MARKETPLACE_ACCOUNT {
        int id PK
        string marketplace
        string name
    }

    MARKETPLACE_PRODUCT {
        int id PK
        int product_id FK
        int marketplace_account_id FK
        string external_id
    }

    PURCHASE {
        int id PK
        string supplier
        date purchase_date
        string status
        datetime created_at
    }

    PURCHASE_ITEM {
        int id PK
        int purchase_id FK
        int product_id FK
        int quantity
        decimal unit_cost
    }

    INVENTORY_LOT {
        int id PK
        int product_id FK
        int purchase_item_id FK
        int initial_quantity
        int remaining_quantity
        decimal unit_cost
        datetime received_at
    }

    SALE {
        int id PK
        int marketplace_account_id FK
        string external_id
        date sale_date
        string status
    }

    SALE_ITEM {
        int id PK
        int sale_id FK
        int product_id FK
        int quantity
        decimal unit_price
    }

    SALE_COST_ALLOCATION {
        int id PK
        int sale_item_id FK
        int inventory_lot_id FK
        int quantity
        decimal unit_cost
    }

    EXPENSE {
        int id PK
        int sale_id FK
        string expense_type
        decimal amount
        string description
    }
```

## 3. Описание таблиц

### PRODUCT

Справочник товаров компании.

Основные поля:

- `sku` — внутренний артикул.
- `name` — наименование товара.
- `category` — категория.
- `is_active` — признак активности.

### MARKETPLACE_ACCOUNT

Аккаунты маркетплейсов.

Хранит площадку и название конкретного аккаунта. Такая структура позволяет в дальнейшем поддерживать несколько аккаунтов одного маркетплейса.

### MARKETPLACE_PRODUCT

Связывает внутренние товары с товарами маркетплейсов.

Позволяет хранить внешние идентификаторы и не зависеть от системы идентификации конкретной площадки.

### PURCHASE

Документ поступления от поставщика.

Содержит дату поступления, поставщика и статус документа.

### PURCHASE_ITEM

Позиции поступления.

Содержит товар, количество и закупочную стоимость единицы. На основании позиции формируется складская партия.

### INVENTORY_LOT

Складская партия товара.

Хранит исходное и оставшееся количество, закупочную стоимость и дату поступления.

Используется для расчёта остатков и FIFO-списания.

Связь с `PURCHASE_ITEM` уникальная: одна позиция поступления формирует одну складскую партию.

### SALE

Документ продажи.

Содержит аккаунт маркетплейса, внешний идентификатор, дату и статус.

Для предотвращения дублирования импортированных операций используется уникальность пары:

`marketplace_account_id + external_id`.

### SALE_ITEM

Позиции продажи.

Содержит товар, количество и цену реализации.

### SALE_COST_ALLOCATION

Распределение себестоимости продажи по складским партиям.

Одна позиция продажи может списывать товар из нескольких партий. Каждая запись фиксирует количество и закупочную стоимость списанного товара.

Таблица позволяет восстановить себестоимость каждой продажи и проследить, из каких поступлений был реализован товар.

### EXPENSE

Расходы, связанные с продажей.

В прототипе используются:

- Комиссия маркетплейса.
- Логистика.
- Реклама.

Структура допускает добавление новых типов расходов.

## 4. Пример движения товара

Рассмотрим товар А.

Поступления:

| Дата | Количество | Цена за единицу |
|---|---:|---:|
| 01.12 | 1 | 800 ₽ |
| 03.12 | 3 | 1 000 ₽ |

Продажа:

| Дата | Количество | Цена продажи |
|---|---:|---:|
| 05.12 | 2 | 1 500 ₽ |

FIFO-списание:

| Партия | Списано | Себестоимость |
|---|---:|---:|
| Поступление 01.12 | 1 | 800 ₽ |
| Поступление 03.12 | 1 | 1 000 ₽ |
| Итого | 2 | 1 800 ₽ |

После продажи остаток составляет 2 единицы из второй партии стоимостью 1 000 ₽ за единицу.

Стоимость остатка: 2 000 ₽.

## 5. Принципы проектирования

- Внутренние идентификаторы отделены от внешних идентификаторов маркетплейсов.
- Поступления и продажи хранятся как отдельные документы с позициями.
- Складской остаток учитывается по партиям, а не только общим количеством товара.
- Себестоимость продажи фиксируется отдельными записями распределения.
- Расходы хранятся отдельно от товарной себестоимости.
- Связи между сущностями обеспечивают возможность проследить движение товара от поступления до продажи.

## 6. Возможные расширения

Для промышленной версии могут быть добавлены:

- Таблицы складов и перемещений между ними.
- Возвраты и корректировки продаж.
- История изменения закупочных цен.
- Платёжные операции и расчёты с маркетплейсами.
- Журнал синхронизаций и импортированных данных.
- История изменений финансовых операций.
- Валюты и курсы пересчёта.