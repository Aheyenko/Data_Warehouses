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
