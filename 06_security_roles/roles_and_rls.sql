-- ============================================================================
-- 6. РОЛІ, ПРАВА ДОСТУПУ ТА ROW-LEVEL SECURITY (RLS)
-- ============================================================================

-- 1. Створення ролей (ідемпотентно)
DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'admin') THEN
        CREATE ROLE admin NOLOGIN;
    END IF;
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'analyst') THEN
        CREATE ROLE analyst NOLOGIN;
    END IF;
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'etl_user') THEN
        CREATE ROLE etl_user NOLOGIN;
    END IF;
END
$$;

-- Надання права поточному власнику БД перемикатися на створені ролі для тестування
GRANT admin, analyst, etl_user TO CURRENT_USER;

-- 2. Права для ролі ADMIN (повний доступ до схем public та dwh)
GRANT ALL PRIVILEGES ON SCHEMA public, dwh TO admin;
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public, dwh TO admin;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public, dwh TO admin;
GRANT ALL PRIVILEGES ON ALL PROCEDURES IN SCHEMA public, dwh TO admin;

-- 3. Права для ролі ETL_USER (читання OLTP з public, запис та запуск процедури в dwh)
GRANT USAGE ON SCHEMA public TO etl_user;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO etl_user;

GRANT USAGE ON SCHEMA dwh TO etl_user;
GRANT SELECT, INSERT, UPDATE, TRUNCATE ON ALL TABLES IN SCHEMA dwh TO etl_user;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA dwh TO etl_user;
GRANT EXECUTE ON PROCEDURE dwh.run_warehouse_etl() TO etl_user;

-- 4. Права для ролі ANALYST (виключно читання вітрин даних у dwh, без доступу до public та логів)
REVOKE ALL ON SCHEMA public FROM analyst;
REVOKE ALL ON ALL TABLES IN SCHEMA public FROM analyst;

GRANT USAGE ON SCHEMA dwh TO analyst;
GRANT SELECT ON dwh.sales_fact, dwh.dim_customer, dwh.dim_product, dwh.dim_date TO analyst;

-- 5. Налаштування Row-Level Security (RLS) для таблиці фактів dwh.sales_fact
ALTER TABLE dwh.sales_fact ENABLE ROW LEVEL SECURITY;

-- Повний доступ до всіх рядків для admin та etl_user
DROP POLICY IF EXISTS policy_admin_etl_all ON dwh.sales_fact;
CREATE POLICY policy_admin_etl_all ON dwh.sales_fact
    FOR ALL
    TO admin, etl_user
    USING (true)
    WITH CHECK (true);

-- Обмеження для analyst: перегляд лише записів для холодильних рядів (refrigerated)
DROP POLICY IF EXISTS policy_analyst_refrigerated_only ON dwh.sales_fact;
CREATE POLICY policy_analyst_refrigerated_only ON dwh.sales_fact
    FOR SELECT
    TO analyst
    USING (row_type = 'refrigerated');

-- ============================================================================
-- ПЕРЕВІРКА РОБОТИ РОЛЕЙ ТА RLS
-- ============================================================================

-- Перевірка фільтрації RLS для analyst (бачить лише row_type = 'refrigerated')
SET ROLE analyst;
SELECT COUNT(*) AS analyst_visible_rows FROM dwh.sales_fact;

-- Перевірка повного доступу для etl_user (бачить усі рядки)
SET ROLE etl_user;
SELECT COUNT(*) AS etl_visible_rows FROM dwh.sales_fact;

-- Повернення до основної ролі
RESET ROLE;
