# Пункти 1 і 2. Warehouse Data Control App

Настільний застосунок на Python із графічним інтерфейсом Tkinter для керування складським обліком. Застосунок працює з базою даних PostgreSQL та розділяє операції перегляду й зміни даних на два режими: `SELECT` та `EDIT`.

## Основні можливості

### Перегляд даних — режим SELECT

- **Ряди складу** — перегляд створених рядів.
- **Комірки ряду** — перегляд комірок вибраного ряду.
- **Комірки всіх рядів** — загальний список комірок із відображенням їхньої зайнятості.
- **Клієнти** — перегляд усіх зареєстрованих клієнтів.
- **Клієнти, які мають товари на складі** — список клієнтів із поточними товарами, кількістю товарів та сумою оплати за добу.
- **Історія руху товарів** — перегляд операцій прибуття та відбуття з датою, клієнтом, товаром і коміркою.
- **Товари, які перебувають на складі** — перегляд активних товарів із клієнтом, категорією, рядом, коміркою, вагою, об'ємом і датою прибуття.
- **Товари, які вже відбули зі складу** — перегляд товарів, що більше не зберігаються на складі, з інформацією про попереднє розміщення та дату відбуття.
- **Історія оплат** — перегляд оплат клієнтів за датами.
- **Топ-10 клієнтів за сумою оплат** — рейтинг клієнтів за загальною сумою оплат із кількістю оплат, середньою сумою та датою останньої оплати.
- **Ієрархія категорій** — відображення дерева категорій із повним шляхом `category_path` та рівнем вкладеності. Для побудови використовується рекурсивний CTE.
- **Зведений звіт оплат** — групування оплат за клієнтами та роками з підсумковими рядками. Для формування звіту використовується `GROUP BY CUBE` та `GROUPING()`.

### Зміна даних — режим EDIT

- **Додавання ряду** складу.
- **Додавання комірок до ряду**.
- **Додавання клієнта**.
- **Додавання категорії** з підтримкою ієрархії категорій.
- **Реєстрація прибуття товарів** із зазначенням клієнта, категорії, ряду та комірки.
- **Реєстрація відбуття товарів** зі складу.

### Облік оплат за зберігання

Кнопка **«Пройти одну добу»** виконує перехід на наступну симульовану добу та формує записи оплат для клієнтів, товари яких перебувають на складі. Сума оплати розраховується на основі тарифу зберігання ряду та кількості товарів клієнта в ньому. Дата операцій і симульованого часу обробляється з урахуванням часового поясу `Europe/Kyiv`.

## Підключення до PostgreSQL

Рядок підключення зберігається в окремому файлі `connection_string.env` у змінній `DATABASE_URL`. Приклад формату наведено у файлі `connection_string.env.example`:

```env
DATABASE_URL=postgresql://USER:PASSWORD@HOST/DATABASE?sslmode=require&channel_binding=require
```

## Скріншоти інтерфейсу

### Головне вікно

![Головне вікно](screenshots/main_window.png)

### Перегляд даних

| Клієнти | Ряди складу |
|---|---|
| ![Клієнти](screenshots/select_clients_window.png) | ![Ряди](screenshots/select_rows_window.png) |

| Усі комірки | Комірки вибраного ряду |
|---|---|
| ![Усі комірки](screenshots/select_all_cells_window.png) | ![Комірки ряду](screenshots/select_cells_of_row_window.png) |

| Категорії | Товари на складі |
|---|---|
| ![Категорії](screenshots/select_category_window.png) | ![Товари на складі](screenshots/select_products_in_warehouse_window.png) |

| Товари, що відбули | Клієнти з товарами на складі |
|---|---|
| ![Товари, що відбули](screenshots/select_departed_products_window.png) | ![Клієнти з товарами](screenshots/select_clients_thta_have_products_window.png) |

| Історія руху | Історія оплат |
|---|---|
| ![Історія руху](screenshots/select_movements_window.png) | ![Історія оплат](screenshots/select_payments_window.png) |

| Топ клієнтів | Зведений звіт оплат |
|---|---|
| ![Топ клієнтів](screenshots/select_top_clients_window.png) | ![Звіт оплат CUBE](screenshots/select_payments_report_cube_window.png) |

### Додавання та реєстрація операцій

| Додавання ряду | Додавання комірок |
|---|---|
| ![Додавання ряду](screenshots/add_row_window.png) | ![Додавання комірок](screenshots/add_cells_window.png) |

| Додавання клієнта | Додавання категорії |
|---|---|
| ![Додавання клієнта](screenshots/add_client_window.png) | ![Додавання категорії](screenshots/add_category_window.png) |

| Прибуття товару | Відбуття товару |
|---|---|
| ![Прибуття товару](screenshots/add_product_arrival_window.png) | ![Відбуття товару](screenshots/add_product_departure_window.png) |

# Пункти 3–4: Data Lake та обробка даних у Spark

## Структура

```
03_04_data_lake_spark/
├── export_to_lake.py                      # Пункт 3: експорт таблиць PostgreSQL → CSV
├── notebooks/
│   ├── 01_csv_to_parquet.ipynb            # Пункт 3: CSV → Parquet (партиціювання, кодеки), Data Lake
│   └── 02_spark_batch_and_streaming.ipynb # Пункт 4: Spark batch + Structured Streaming
├── data_lake/
│   └── raw/csv/                           # CSV, вивантажені з PostgreSQL
└── requirements.txt
```

Для запуску `export_to_lake.py` поклади в цю папку файл `connection_string.env` (`DATABASE_URL=...`).
Його кожен учасник отримує від власника бази особисто. У репозиторій він не потрапляє, бо його виключає `.gitignore`.

## Підготовка (один раз)

Потрібен Python 3.10+. Команди виконуються з папки `03_04_data_lake_spark/`.

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

## Пункт 3. Data Lake

### Крок 1. PostgreSQL → CSV (локально)

```bash
.venv/bin/python export_to_lake.py
```

Скрипт:
- підключається до бази **лише для читання**;
- вивантажує всі таблиці схеми `public` у `data_lake/raw/csv/<таблиця>.csv`;
- записує час у київському часовому поясі (`Europe/Kyiv`);
- створює `_export_manifest.json` з кількістю рядків і часом експорту.

Повторний запуск перезаписує файли, тому дані не дублюються.

### Крок 2. CSV → Parquet: ноутбук `01_csv_to_parquet`

- профайлінг даних (рядки, NULL, дублікати);
- партиціювання за місяцем: `payments` за `payment_month`, `movements` за `movement_month`, `products` за `created_month`;
- порівняння кодеків `uncompressed / snappy / gzip / zstd` і обґрунтування вибору (**snappy**);
- перевірка, що в CSV і Parquet однакова кількість рядків, і демонстрація partition pruning.

Структура Data Lake після запуску:

```
data_lake/
├── raw/csv/                       CSV з PostgreSQL
├── processed/parquet/<таблиця>/   Parquet (snappy), payment_month=YYYY-MM/...
├── analytics/                     результати Spark batch
└── stream/                        вхідні файли та результат стрімінгу
```

## Пункт 4. Spark: ноутбук `02_spark_batch_and_streaming`

- **Batch:** дохід по місяцях (сума оплат, кількість оплат і клієнтів, середня оплата,
  зміна до попереднього місяця в %, кумулятивний дохід) і рейтинг клієнтів за доходом у кожному місяці.
  Результати пишуться в `analytics/`, а в Databricks ще й у таблиці
  `workspace.default.monthly_revenue` та `workspace.default.revenue_by_client_month`.
- **Streaming:** генератор порціями підкладає JSON-файли з новими оплатами.
  Spark Structured Streaming рахує дохід у **tumbling window 10 хв** з **watermark 15 хв**.
  Демо показує, що подія, яка запізнилася більше ніж на watermark, відкидається, а трохи запізніла подія враховується.
  Наприкінці результат стрімінгу порівнюється з batch-підрахунком тих самих подій.

## Як запустити ноутбуки

### Databricks (Free Edition)
1. **Workspace → Import**: імпортуй обидва `.ipynb` з папки `notebooks/`.
   Або підключи цей репозиторій через **Git folder**.
2. Запусти першу клітинку `01_csv_to_parquet`. Вона створить Volume `workspace.default.data_lake`.
3. **Catalog → workspace → default → Volumes → data_lake**: створи папки `raw/csv` і завантаж туди CSV з `data_lake/raw/csv/`.
4. Запусти `01_csv_to_parquet` повністю, потім `02_spark_batch_and_streaming`.

На безкоштовному (serverless) Databricks стрімінг працює з `trigger(availableNow=True)`.
Тому кожну порцію подій ноутбук обробляє окремим запуском, а стан зберігається в checkpoint.

### Google Colab
1. Відкрий ноутбук у Colab (File → Upload notebook або з GitHub).
2. Завантаж CSV у `/content/data_lake/raw/csv/` (панель Files ліворуч).
3. Запусти всі клітинки. Якщо Colab не знайде `pyspark`, виконай `!pip install pyspark`.

### Локально
Потрібна Java 17 і `pip install pyspark jupyter`. Ноутбуки запускаються з папки `notebooks/`,
і Data Lake за замовчуванням лежить у `../data_lake` (шлях можна змінити змінною `LAKE_PATH`).

## Що видно в даних зараз

- `payments`: 661 оплата за 04.12.2026–01.05.2027, 6 місяців (6 партицій `payment_month`).
  Крайні місяці неповні: грудень починається з 4-го, а травень складається лише з одного дня.
  Тому для порівняння місяців є стовпець `avg_daily_revenue`.
- Після кожного оновлення бази треба повторно запустити `export_to_lake.py`, заново завантажити CSV у Volume
  і перезапустити обидва ноутбуки.
- Профайлінг показав: у `warehouse_rows` є два рядки з однаковими `row_type` і ціною, а в `products`
  20 рядків повторюють інші рядки в усьому, крім `id`. `cell_id` = NULL у товарів, які вже відбули зі складу.



# Пункт 5. Data_Warehouses

### Скріншоти роботи DWH
* **Журнал запусків (`dwh.etl_log`):**
  ![ETL Log](05_dwh/etl_log.png)
* **Історія змін клієнта SCD Type 2 (`dwh.dim_customer`):**
  ![SCD2](05_dwh/dim_customer.png)
* **Відбраковані записи (`dwh.rejected_rows`):**
  ![Rejected Rows](05_dwh/rejected_rows.png)
* **Таблиця фактів (`dwh.sales_fact`):**
  ![Sales Fact](05_dwh/sales_fact.png)


```mermaid
erDiagram
    dim_date ||--o{ sales_fact : "date_key"
    dim_customer ||--o{ sales_fact : "customer_sk"
    dim_product ||--o{ sales_fact : "product_sk"
    etl_log ||--o{ rejected_rows : "run_id"

    dim_date {
        int date_key PK
        date full_date
        int year
        int quarter
        int month
        varchar month_name
        int day_of_week
        boolean is_weekend
    }

    dim_customer {
        serial customer_sk PK
        int customer_id
        varchar customer_name
        timestamp valid_from
        timestamp valid_to
        boolean is_current
    }

    dim_product {
        serial product_sk PK
        int product_id
        varchar product_name
        varchar category_name
        varchar root_category_name
        text category_path
        varchar row_type
        numeric weight
        numeric volume
    }

    sales_fact {
        bigserial fact_id PK
        int date_key FK
        int customer_sk FK
        int product_sk FK
        int cell_id
        varchar row_type
        numeric daily_storage_revenue
        int days_stored_count
    }

    etl_log {
        serial run_id PK
        varchar pipeline_name
        timestamp started_at
        timestamp finished_at
        varchar status
        int rows_inserted
        int rows_updated
        int rows_rejected
        text error_message
    }

    rejected_rows {
        serial reject_id PK
        int run_id FK
        varchar source_table
        jsonb raw_payload
        varchar reject_reason
        timestamp rejected_at
    }
```

### Пункт 6. Перевірка роботи прав та RLS
* **Видимі рядки для ролі `analyst` (фільтрація RLS — лише `refrigerated`):**
  ![Analyst Visible Rows](06_security_roles/analyst_visible_rows.png)
* **Видимі рядки для ролі `etl_user` (повний доступ до всіх записів):**
  ![ETL Visible Rows](06_security_roles/etl_visible_rows.png)
* **Заборона доступу аналітика до OLTP-таблиць (`permission denied`):**
  ![Permission Denied](06_security_roles/permission_denied.png)



## Пункт 7. Оркестрація процесу (End-to-End Pipeline)

Для автоматизації повного життєвого циклу даних реалізовано Python-оркестратор (`07_orchestration/orchestrator.py`), який об'єднує кроки 3–6 в єдиний послідовний конвеєр із централізованим логуванням кожного етапу в таблицю `dwh.etl_log`:

1. **Extract (`Step 3`):** витягування сирих даних з OLTP (PostgreSQL) та збереження у партиційований Data Lake (`Parquet` + `Snappy`).
2. **Transform (`Step 4`):** очищення та обчислення місячних агрегацій доходу.
3. **Load (`Step 5`):** ідемпотентне завантаження у Star Schema (`dwh.run_warehouse_etl()`), оновлення історії SCD Type 2 та перевірка якості даних (`rejected_rows`).
4. **Reporting & Security (`Step 6`):** оновлення матеріалізованої вітрини звітності `dwh.mv_monthly_storage_report` та застосування прав доступу для ролі `analyst`.

### Лог виконання конвеєра (`dwh.etl_log`)
![Orchestration Log](07_orchestration/etl_log_pipeline.png)



# Пункт 8. Візуалізація даних у Power BI

Цей розділ проєкту описує, як до сховища даних (DWH) у PostgreSQL (Neon) підключено Power BI і побудовано дашборд.


---

## Виконані кроки

- Power BI Desktop підключено до сховища в Neon (схема `dwh`).
- Побудовано дашборди: **дохід по місяцях**, **топ клієнти**, **топ товари**, **продажі за категоріями**.
- Додано метрику **Time Intelligence**: зміна доходу до попереднього місяця (**MoM**).
- Додано інтерактивні елементи: **drill-through** по клієнту та **what-if параметр** знижки.

Використані таблиці зіркової схеми (схема `dwh`):

| Таблиця | Призначення |
|---|---|
| `sales_fact` | Факти: дохід за зберігання, кількість днів зберігання |
| `dim_customer` | Клієнти (SCD 2 типу) |
| `dim_product` | Товари та їхні категорії |
| `dim_date` | Календар |

Службові таблиці `etl_log`, `rejected_rows`, `stg_clients` у Power BI не завантажувались.

---

## Підключення Power BI до сховища

База даних знаходиться в хмарі Neon, тому Power BI підключається через інтернет. 
Параметри підключення витягнуто з connection string у Neon (облікові дані в репозиторії відсутні).

---

## Модель даних і зв'язки

Між таблицями створено три зв'язки типу **один-до-багатьох (1:\*)** з напрямком фільтра **Один**. На боці «один» стоїть вимір, на боці «багато» стоїть факт.

| Вимір (один) | Факт (багато) |
|---|---|
| `dim_date[date_key]` | `sales_fact[date_key]` |
| `dim_customer[customer_sk]` | `sales_fact[customer_sk]` |
| `dim_product[product_sk]` | `sales_fact[product_sk]` |

**Подання моделі:** 

![Модель даних](model.png)

---

## Таблиця дат

Для роботи Time Intelligence таблицю `dim_date` позначено як таблицю дат за стовпцем `full_date`.

Стовпець `month_name` відсортовано за стовпцем `month`, щоб місяці йшли в календарному порядку, а не за алфавітом.

---

## Міри DAX

```dax
Дохід = SUM(sales_fact[daily_storage_revenue])
```

```dax
Дні зберігання = SUM(sales_fact[days_stored_count])
```

```dax
Дохід минулого місяця =
CALCULATE([Дохід], DATEADD(dim_date[full_date], -1, MONTH))
```

```dax
Дохід MoM % =
DIVIDE([Дохід] - [Дохід минулого місяця], [Дохід минулого місяця])
```

Формат міри `Дохід MoM %` — **Відсоток**.

**Міри:** 

![Міри DAX](measure.png)

---

##  Дашборди

###  Дохід по місяцях

- Візуалізація: **лінійна діаграма**.
- Вісь X: `dim_date[year]`, `dim_date[month_name]`. Значення: `Дохід`.

![Дохід по місяцях](income_by_month.png)`

###  Топ-5 клієнтів

- Візуалізація: **лінійчата діаграма з групуванням**.
- Вісь Y: `dim_customer[customer_name]`. Значення: `Дохід`.
- Фільтр на візуалізації: **Верхні N → 5, за значенням `Дохід`**.

![Топ клієнти](income_by_client.png)`

###  Топ-10 товарів

- Візуалізація: **лінійчата діаграма з групуванням**.
- Вісь Y: `dim_product[product_name]`. Значення: `Дохід`.
- Фільтр: **Верхні N → 10, за значенням `Дохід`**.

![Топ товари](top_10_product.png)

###  Продажі за категоріями

- Візуалізація: **кругова діаграма**.
- Легенда: `dim_product[root_category_name]`. Значення: `Дохід`.

![Продажі за категоріями](sales_by_category.png)

###  Зрізи

Додано **зрізи** за роком (`dim_date[year]`) і місяцем (`dim_date[month_name]`), які фільтрують усі візуалізації на сторінці.

![Головна сторінка](dashboard_main.png)

---

##  Time Intelligence (MoM)

Метрика **MoM** (month-over-month) показує, на скільки відсотків змінився дохід порівняно з попереднім місяцем.

- Використано міри `Дохід минулого місяця` та `Дохід MoM %`.
- Для відображення додано **картку** з мірою `Дохід MoM %` та картку з мірою `Дохід`.
- Для коректного розрахунку на сторінці вибирається конкретний рік і місяць .

![MoM](mom_cards.png)

---

##  Інтерактивний елемент

### Drill-through по клієнту

Створено другу сторінку **«Деталі клієнта»**:

1. Поле `dim_customer[customer_name]` додано в розділ **Наскрізна деталізація**.
2. На сторінці розміщено **таблицю** з полями `dim_product[product_name]`, `dim_product[category_name]`, `Дохід`, `Дні зберігання`.
3. З головної сторінки: права кнопка миші на клієнті в діаграмі «Топ клієнти» → **Детальний перехід → Деталі клієнта**.

Так можна перейти від загального дашборду до деталей по конкретному клієнту.

![Сторінка Деталі клієнта](drillthrough_page.png)


### What-if параметр

Створено параметр **«Знижка %»** (**Моделювання → Новий параметр → Діапазон**): від 0 до 50 із кроком 5, зі зрізом на сторінці. На його основі створено міру:

```dax
Дохід зі знижкою =
[Дохід] * (1 - 'Знижка %'[Знижка % Значення] / 100)
```

Рухаючи повзунок, можна побачити, як змінився б дохід за різної знижки.

![What-if параметр](whatif.png)


---
