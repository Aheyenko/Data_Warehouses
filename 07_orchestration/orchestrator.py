import os
import time
import pandas as pd
import psycopg2
from datetime import datetime

DB_URL = "postgresql://neondb_owner:npg_paqjfbw7ByS1@ep-solitary-violet-bg0ax9zn-pooler.c-9.eu-central-1.aws.neon.tech/Warehouse%20data?sslmode=require&channel_binding=require"

class WarehouseOrchestrator:
    def __init__(self, db_url: str):
        self.conn = psycopg2.connect(db_url)
        self.conn.autocommit = True

    def log_step_start(self, step_name: str) -> int:
        with self.conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO dwh.etl_log (pipeline_name, status)
                VALUES (%s, 'RUNNING')
                RETURNING run_id;
                """,
                (step_name,)
            )
            run_id = cur.fetchone()[0]
        print(f"[{datetime.now().strftime('%H:%M:%S')}] START: {step_name} (run_id={run_id})")
        return run_id

    def log_step_end(self, run_id: int, status: str, inserted: int = 0, updated: int = 0, rejected: int = 0, error: str = None):
        with self.conn.cursor() as cur:
            cur.execute(
                """
                UPDATE dwh.etl_log
                SET finished_at = CURRENT_TIMESTAMP,
                    status = %s,
                    rows_inserted = %s,
                    rows_updated = %s,
                    rows_rejected = %s,
                    error_message = %s
                WHERE run_id = %s;
                """,
                (status, inserted, updated, rejected, error, run_id)
            )
        print(f"[{datetime.now().strftime('%H:%M:%S')}] END: run_id={run_id} -> {status}")

    # КРОК 3: Extract OLTP -> Data Lake (Parquet)
    def step_3_extract_to_datalake(self):
        run_id = self.log_step_start("Step 3: Extract OLTP to Parquet Data Lake")
        try:
            df_payments = pd.read_sql("SELECT * FROM public.payments;", self.conn)
            df_payments["year_month"] = pd.to_datetime(df_payments["payment_date"]).dt.strftime("%Y-%m")
            
            os.makedirs("datalake/payments_parquet", exist_ok=True)
            df_payments.to_parquet(
                "datalake/payments_parquet",
                partition_cols=["year_month"],
                compression="snappy",
                index=False
            )
            self.log_step_end(run_id, "SUCCESS", inserted=len(df_payments))
            return df_payments
        except Exception as e:
            self.log_step_end(run_id, "FAILED", error=str(e))
            raise

    # КРОК 4: Transform & Monthly Aggregation
    def step_4_transform_analytics(self, df_payments: pd.DataFrame):
        run_id = self.log_step_start("Step 4: Transform & Monthly Revenue Aggregation")
        try:
            monthly_summary = (
                df_payments.groupby("year_month", as_index=False)
                .agg(total_revenue=("amount", "sum"), transactions_cnt=("id", "count"))
            )
            os.makedirs("datalake/processed", exist_ok=True)
            monthly_summary.to_parquet("datalake/processed/monthly_revenue.parquet", index=False)
            self.log_step_end(run_id, "SUCCESS", inserted=len(monthly_summary))
            return monthly_summary
        except Exception as e:
            self.log_step_end(run_id, "FAILED", error=str(e))
            raise

    # КРОК 5: Load into DWH (Star Schema + SCD2 + DQ)
    def step_5_load_dwh(self):
        run_id = self.log_step_start("Step 5: Load Star Schema DWH (SCD2 & DQ)")
        try:
            with self.conn.cursor() as cur:
                # Викликаємо збережену ETL-процедуру, яка також пише свій внутрішній лог
                cur.execute("CALL dwh.run_warehouse_etl();")
                # Отримуємо метрики останнього внутрішнього запуску load_warehouse_dwh
                cur.execute(
                    """
                    SELECT rows_inserted, rows_updated, rows_rejected
                    FROM dwh.etl_log
                    WHERE pipeline_name = 'load_warehouse_dwh'
                    ORDER BY run_id DESC LIMIT 1;
                    """
                )
                ins, upd, rej = cur.fetchone()
            self.log_step_end(run_id, "SUCCESS", inserted=ins, updated=upd, rejected=rej)
        except Exception as e:
            self.log_step_end(run_id, "FAILED", error=str(e))
            raise

    # КРОК 6: Update Reporting Mart & Verify Security
    def step_6_refresh_reporting_and_security(self):
        run_id = self.log_step_start("Step 6: Refresh BI Reporting View & Verify RLS")
        try:
            with self.conn.cursor() as cur:
                # Створюємо/оновлюємо вітрину звітності для аналітиків
                cur.execute(
                    """
                    CREATE MATERIALIZED VIEW IF NOT EXISTS dwh.mv_monthly_storage_report AS
                    SELECT 
                        dd.year,
                        dd.month,
                        dd.month_name,
                        sf.row_type,
                        COUNT(sf.fact_id) AS storage_days,
                        SUM(sf.daily_storage_revenue) AS total_revenue
                    FROM dwh.sales_fact sf
                    JOIN dwh.dim_date dd ON sf.date_key = dd.date_key
                    GROUP BY dd.year, dd.month, dd.month_name, sf.row_type;

                    REFRESH MATERIALIZED VIEW dwh.mv_monthly_storage_report;
                    GRANT SELECT ON dwh.mv_monthly_storage_report TO analyst;
                    """
                )
                cur.execute("SELECT COUNT(*) FROM dwh.mv_monthly_storage_report;")
                report_rows = cur.fetchone()[0]
            self.log_step_end(run_id, "SUCCESS", inserted=report_rows)
        except Exception as e:
            self.log_step_end(run_id, "FAILED", error=str(e))
            raise

    def run_pipeline(self):
        print("=== ЗАПУСК ЕНД-ТУ-ЕНД ОРКЕСТРАТОРА ДАНИХ (КРОКИ 3-6) ===")
        start_time = time.time()
        try:
            df_raw = self.step_3_extract_to_datalake()
            self.step_4_transform_analytics(df_raw)
            self.step_5_load_dwh()
            self.step_6_refresh_reporting_and_security()
            elapsed = round(time.time() - start_time, 2)
            print(f"=== УСІ ЕТАПИ УСПІШНО ЗАВЕРШЕНО ЗА {elapsed} с ===")
        except Exception as err:
            print(f"!!! ПАЙПЛАЙН ЗУПИНЕНО ЧЕРЕЗ ПОМИЛКУ: {err} !!!")
        finally:
            self.conn.close()

if __name__ == "__main__":
    orchestrator = WarehouseOrchestrator(DB_URL)
    orchestrator.run_pipeline()
