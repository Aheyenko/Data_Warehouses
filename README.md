## Warehouse Database Project

У межах 1-го та 2-го кроків проєкту реалізовано базу даних складського приміщення та настільний застосунок для роботи з нею.

- `01_database_setup/` — SQL-скрипти створення таблиць, індексів, функції та тригера.
- `02_database_data_app/` — Python-застосунок, залежності, приклад файлу налаштування підключення та скріншоти інтерфейсу.

Опис можливостей застосунку та скріншоти: [README застосунку](02_database_data_app/README.md).

---

# Data_Warehouses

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

### Перевірка роботи прав та RLS
* **Видимі рядки для ролі `analyst` (фільтрація RLS — лише `refrigerated`):**
  ![Analyst Visible Rows](06_security_roles/analyst_visible_rows.png)
* **Видимі рядки для ролі `etl_user` (повний доступ до всіх записів):**
  ![ETL Visible Rows](06_security_roles/etl_visible_rows.png)
* **Заборона доступу аналітика до OLTP-таблиць (`permission denied`):**
  ![Permission Denied](06_security_roles/permission_denied.png)



## 7. Оркестрація процесу (End-to-End Pipeline)

Для автоматизації повного життєвого циклу даних реалізовано Python-оркестратор (`07_orchestration/orchestrator.py`), який об'єднує кроки 3–6 в єдиний послідовний конвеєр із централізованим логуванням кожного етапу в таблицю `dwh.etl_log`:

1. **Extract (`Step 3`):** витягування сирих даних з OLTP (PostgreSQL) та збереження у партиційований Data Lake (`Parquet` + `Snappy`).
2. **Transform (`Step 4`):** очищення та обчислення місячних агрегацій доходу.
3. **Load (`Step 5`):** ідемпотентне завантаження у Star Schema (`dwh.run_warehouse_etl()`), оновлення історії SCD Type 2 та перевірка якості даних (`rejected_rows`).
4. **Reporting & Security (`Step 6`):** оновлення матеріалізованої вітрини звітності `dwh.mv_monthly_storage_report` та застосування прав доступу для ролі `analyst`.

### Лог виконання конвеєра (`dwh.etl_log`)
![Orchestration Log](07_orchestration/etl_log_pipeline.png)