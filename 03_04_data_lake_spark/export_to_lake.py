"""
Пункт 3 (частина 1): експорт даних з PostgreSQL у CSV.

Скрипт підключається до бази (рядок підключення береться з connection_string.env),
вивантажує ВСІ таблиці схеми public у папку data_lake/raw/csv/ — по одному CSV на таблицю
— і записує поруч _export_manifest.json з кількістю рядків і часом експорту.

Час (timestamptz) вивантажується як локальний час Києва без зсуву,
наприклад "2026-12-03 16:46:25", щоб Spark міг його прочитати без додаткових налаштувань.

Запуск:
    .venv/bin/python export_to_lake.py
"""

import json
import os
from datetime import datetime, timezone

import psycopg2
from dotenv import load_dotenv

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ENV_FILE = os.path.join(BASE_DIR, "connection_string.env")
OUTPUT_DIR = os.path.join(BASE_DIR, "data_lake", "raw", "csv")
BUSINESS_TZ = "Europe/Kyiv"


def get_tables(cursor):
    cursor.execute(
        """
        SELECT table_name
        FROM information_schema.tables
        WHERE table_schema = 'public' AND table_type = 'BASE TABLE'
        ORDER BY table_name;
        """
    )
    return [row[0] for row in cursor.fetchall()]


def build_select(cursor, table):
    """SELECT з усіма стовпцями; timestamptz переводимо в київський час."""
    cursor.execute(
        """
        SELECT column_name, data_type
        FROM information_schema.columns
        WHERE table_schema = 'public' AND table_name = %s
        ORDER BY ordinal_position;
        """,
        (table,),
    )
    columns = []
    for name, data_type in cursor.fetchall():
        quoted = '"' + name.replace('"', '""') + '"'
        if data_type == "timestamp with time zone":
            columns.append(f"({quoted} AT TIME ZONE '{BUSINESS_TZ}')::timestamp(0) AS {quoted}")
        else:
            columns.append(quoted)
    quoted_table = '"' + table.replace('"', '""') + '"'
    return f"SELECT {', '.join(columns)} FROM public.{quoted_table} ORDER BY 1"


def main():
    load_dotenv(ENV_FILE)
    database_url = os.getenv("DATABASE_URL")
    if not database_url:
        raise SystemExit(f"Не знайдено DATABASE_URL у файлі {ENV_FILE}")

    os.makedirs(OUTPUT_DIR, exist_ok=True)
    manifest = {
        "exported_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "timestamps_timezone": BUSINESS_TZ,
        "tables": {},
    }

    conn = psycopg2.connect(database_url, sslmode="require", connect_timeout=10)
    try:
        # Тільки читання: експорт не може нічого змінити в спільній базі.
        conn.set_session(readonly=True)
        with conn.cursor() as cursor:
            tables = get_tables(cursor)
            for table in tables:
                query = build_select(cursor, table)
                path = os.path.join(OUTPUT_DIR, f"{table}.csv")
                with open(path, "w", encoding="utf-8", newline="") as f:
                    cursor.copy_expert(f"COPY ({query}) TO STDOUT WITH CSV HEADER", f)
                cursor.execute(f"SELECT count(*) FROM ({query}) AS t")
                rows = cursor.fetchone()[0]
                manifest["tables"][table] = {"file": f"{table}.csv", "rows": rows}
                print(f"  {table:<16} {rows:>6} рядків -> {os.path.relpath(path, BASE_DIR)}")
    finally:
        conn.close()

    with open(os.path.join(OUTPUT_DIR, "_export_manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)

    print(f"\nГотово: {len(manifest['tables'])} таблиць у {os.path.relpath(OUTPUT_DIR, BASE_DIR)}/")


if __name__ == "__main__":
    main()
