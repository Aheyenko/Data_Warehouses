-- ============================================================================
-- 5. МОДЕЛЮВАННЯ СХОВИЩА ДАНИХ (DWH) — STAR SCHEMA + SCD TYPE 2 + ETL
-- ============================================================================

CREATE SCHEMA IF NOT EXISTS dwh;

-- 1. Журнал запусків ETL
CREATE TABLE IF NOT EXISTS dwh.etl_log (
    run_id SERIAL PRIMARY KEY,
    pipeline_name VARCHAR(100) NOT NULL,
    started_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    finished_at TIMESTAMP,
    status VARCHAR(20) NOT NULL CHECK (status IN ('RUNNING', 'SUCCESS', 'FAILED')),
    rows_inserted INT DEFAULT 0,
    rows_updated INT DEFAULT 0,
    rows_rejected INT DEFAULT 0,
    error_message TEXT
);

-- 2. Таблиця відбракованих рядків (Data Quality)
CREATE TABLE IF NOT EXISTS dwh.rejected_rows (
    reject_id SERIAL PRIMARY KEY,
    run_id INT REFERENCES dwh.etl_log(run_id),
    source_table VARCHAR(50) NOT NULL,
    raw_payload JSONB NOT NULL,
    reject_reason VARCHAR(255) NOT NULL,
    rejected_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- 3. Буферна таблиця для сирих даних клієнтів (Staging)
CREATE TABLE IF NOT EXISTS dwh.stg_clients (
    id INT,
    name VARCHAR(255)
);

-- 4. Вимір дат (Dim Date)
CREATE TABLE IF NOT EXISTS dwh.dim_date (
    date_key INT PRIMARY KEY,
    full_date DATE UNIQUE NOT NULL,
    year INT NOT NULL,
    quarter INT NOT NULL,
    month INT NOT NULL,
    month_name VARCHAR(20) NOT NULL,
    day_of_week INT NOT NULL,
    is_weekend BOOLEAN NOT NULL
);

-- 5. Вимір клієнтів (Dim Customer — SCD Type 2)
CREATE TABLE IF NOT EXISTS dwh.dim_customer (
    customer_sk SERIAL PRIMARY KEY,
    customer_id INT NOT NULL,
    customer_name VARCHAR(255) NOT NULL,
    valid_from TIMESTAMP NOT NULL,
    valid_to TIMESTAMP NOT NULL DEFAULT '9999-12-31 23:59:59',
    is_current BOOLEAN NOT NULL DEFAULT TRUE
);
CREATE INDEX IF NOT EXISTS idx_dim_customer_bk ON dwh.dim_customer(customer_id, is_current);

-- 6. Вимір товарів (Dim Product — SCD Type 1)
CREATE TABLE IF NOT EXISTS dwh.dim_product (
    product_sk SERIAL PRIMARY KEY,
    product_id INT UNIQUE NOT NULL,
    product_name VARCHAR(255) NOT NULL,
    category_name VARCHAR(100) NOT NULL,
    root_category_name VARCHAR(100) NOT NULL,
    category_path TEXT NOT NULL,
    row_type VARCHAR(20) NOT NULL,
    weight NUMERIC(10, 2),
    volume NUMERIC(10, 2)
);

-- 7. Таблиця фактів (Sales Fact)
CREATE TABLE IF NOT EXISTS dwh.sales_fact (
    fact_id BIGSERIAL PRIMARY KEY,
    date_key INT NOT NULL REFERENCES dwh.dim_date(date_key),
    customer_sk INT NOT NULL REFERENCES dwh.dim_customer(customer_sk),
    product_sk INT NOT NULL REFERENCES dwh.dim_product(product_sk),
    cell_id INT NOT NULL,
    row_type VARCHAR(20) NOT NULL,
    daily_storage_revenue NUMERIC(10, 2) NOT NULL CHECK (daily_storage_revenue >= 0),
    days_stored_count INT NOT NULL DEFAULT 1,
    UNIQUE (date_key, product_sk)
);

-- ============================================================================
-- ІДЕМПОТЕНТНА ПРОЦЕДУРА ETL (SCD2 + MERGE / ON CONFLICT + DATA QUALITY)
-- ============================================================================

CREATE OR REPLACE PROCEDURE dwh.run_warehouse_etl()
LANGUAGE plpgsql
AS $$
DECLARE
    v_run_id INT;
    v_inserted INT := 0;
    v_updated INT := 0;
    v_rejected INT := 0;
    v_temp_count INT := 0;
BEGIN
    INSERT INTO dwh.etl_log (pipeline_name, status)
    VALUES ('load_warehouse_dwh', 'RUNNING')
    RETURNING run_id INTO v_run_id;

    -- Наповнення dim_date
    INSERT INTO dwh.dim_date (date_key, full_date, year, quarter, month, month_name, day_of_week, is_weekend)
    SELECT 
        TO_CHAR(d, 'YYYYMMDD')::INT, d::DATE,
        EXTRACT(YEAR FROM d)::INT, EXTRACT(QUARTER FROM d)::INT, EXTRACT(MONTH FROM d)::INT,
        TRIM(TO_CHAR(d, 'Month')), EXTRACT(ISODOW FROM d)::INT, EXTRACT(ISODOW FROM d) IN (6, 7)
    FROM generate_series('2025-01-01'::DATE, '2027-12-31'::DATE, '1 day'::INTERVAL) AS d
    ON CONFLICT (date_key) DO NOTHING;

    -- Перевірка якості даних клієнтів -> rejected_rows
    WITH all_clients AS (
        SELECT id, name FROM public.clients
        UNION ALL
        SELECT id, name FROM dwh.stg_clients
    ),
    bad_clients AS (
        SELECT id, name FROM all_clients
        WHERE name IS NULL OR TRIM(name) = '' OR id IS NULL
    )
    INSERT INTO dwh.rejected_rows (run_id, source_table, raw_payload, reject_reason)
    SELECT v_run_id, 'clients', row_to_json(bad_clients)::JSONB, 'Empty/NULL client name or NULL id'
    FROM bad_clients;
    
    GET DIAGNOSTICS v_temp_count = ROW_COUNT;
    v_rejected := v_rejected + v_temp_count;

    -- SCD Type 2: закриття старих версій клієнтів при зміні атрибута
    UPDATE dwh.dim_customer d
    SET valid_to = CURRENT_TIMESTAMP, is_current = FALSE
    FROM public.clients s
    WHERE d.customer_id = s.id AND d.is_current = TRUE
      AND TRIM(s.name) <> '' AND d.customer_name IS DISTINCT FROM s.name;

    GET DIAGNOSTICS v_temp_count = ROW_COUNT;
    v_updated := v_updated + v_temp_count;

    -- SCD Type 2: вставка нових клієнтів або нових версій
    INSERT INTO dwh.dim_customer (customer_id, customer_name, valid_from, valid_to, is_current)
    SELECT 
        s.id, s.name, 
        CASE WHEN EXISTS (SELECT 1 FROM dwh.dim_customer d2 WHERE d2.customer_id = s.id) 
             THEN CURRENT_TIMESTAMP ELSE '2000-01-01 00:00:00'::TIMESTAMP END,
        '9999-12-31 23:59:59', TRUE
    FROM public.clients s
    WHERE s.name IS NOT NULL AND TRIM(s.name) <> ''
      AND NOT EXISTS (SELECT 1 FROM dwh.dim_customer d WHERE d.customer_id = s.id AND d.is_current = TRUE);

    GET DIAGNOSTICS v_temp_count = ROW_COUNT;
    v_inserted := v_inserted + v_temp_count;

    -- Завантаження dim_product (SCD Type 1 + рекурсивний CTE для ієрархії категорій)
    WITH RECURSIVE cat_tree AS (
        SELECT id, name, parent_id, row_type, name AS root_name, name::TEXT AS category_path
        FROM public.categories WHERE parent_id IS NULL
        UNION ALL
        SELECT c.id, c.name, c.parent_id, ct.row_type, ct.root_name, ct.category_path || ' -> ' || c.name
        FROM public.categories c JOIN cat_tree ct ON c.parent_id = ct.id
    )
    INSERT INTO dwh.dim_product (product_id, product_name, category_name, root_category_name, category_path, row_type, weight, volume)
    SELECT p.id, p.name, ct.name, ct.root_name, ct.category_path, ct.row_type, p.weight, p.volume
    FROM public.products p JOIN cat_tree ct ON p.category_id = ct.id
    WHERE p.name IS NOT NULL AND TRIM(p.name) <> ''
    ON CONFLICT (product_id) DO UPDATE SET
        product_name = EXCLUDED.product_name, category_name = EXCLUDED.category_name,
        root_category_name = EXCLUDED.root_category_name, category_path = EXCLUDED.category_path,
        row_type = EXCLUDED.row_type, weight = EXCLUDED.weight, volume = EXCLUDED.volume;

    GET DIAGNOSTICS v_temp_count = ROW_COUNT;
    v_inserted := v_inserted + v_temp_count;

    -- Завантаження sales_fact (ідемпотентний MERGE через ON CONFLICT)
    WITH product_intervals AS (
        SELECT m_arr.product_id, m_arr.client_id, m_arr.cell_id, m_arr.occurred_at::DATE AS arrival_date,
               COALESCE(MIN(m_dep.occurred_at::DATE), '9999-12-31'::DATE) AS departure_date
        FROM public.movements m_arr
        LEFT JOIN public.movements m_dep 
            ON m_arr.product_id = m_dep.product_id AND m_dep.movement_type = 'departure' AND m_dep.occurred_at >= m_arr.occurred_at
        WHERE m_arr.movement_type = 'arrival'
        GROUP BY m_arr.product_id, m_arr.client_id, m_arr.cell_id, m_arr.occurred_at
    )
    INSERT INTO dwh.sales_fact (date_key, customer_sk, product_sk, cell_id, row_type, daily_storage_revenue, days_stored_count)
    SELECT 
        TO_CHAR(pay.payment_date, 'YYYYMMDD')::INT, dc.customer_sk, dp.product_sk,
        pi.cell_id, wr.row_type, wr.storage_price_per_day, 1
    FROM public.payments pay
    JOIN product_intervals pi ON pay.client_id = pi.client_id AND pay.payment_date BETWEEN pi.arrival_date AND pi.departure_date
    JOIN public.cells c ON pi.cell_id = c.id
    JOIN public.warehouse_rows wr ON c.row_id = wr.id
    JOIN dwh.dim_product dp ON pi.product_id = dp.product_id
    JOIN dwh.dim_customer dc ON pay.client_id = dc.customer_id 
        AND (pay.payment_date + TIME '12:00:00') >= dc.valid_from AND (pay.payment_date + TIME '12:00:00') < dc.valid_to
    WHERE pay.amount > 0
    ON CONFLICT (date_key, product_sk) DO UPDATE SET
        customer_sk = EXCLUDED.customer_sk, cell_id = EXCLUDED.cell_id,
        row_type = EXCLUDED.row_type, daily_storage_revenue = EXCLUDED.daily_storage_revenue;

    GET DIAGNOSTICS v_temp_count = ROW_COUNT;
    v_inserted := v_inserted + v_temp_count;

    TRUNCATE TABLE dwh.stg_clients;

    UPDATE dwh.etl_log
    SET finished_at = CURRENT_TIMESTAMP, status = 'SUCCESS',
        rows_inserted = v_inserted, rows_updated = v_updated, rows_rejected = v_rejected
    WHERE run_id = v_run_id;

EXCEPTION WHEN OTHERS THEN
    UPDATE dwh.etl_log
    SET finished_at = CURRENT_TIMESTAMP, status = 'FAILED', error_message = SQLERRM
    WHERE run_id = v_run_id;
    RAISE;
END;
$$;
