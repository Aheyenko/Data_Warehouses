import os
import psycopg2
from decimal import Decimal, InvalidOperation
from dotenv import load_dotenv
import uuid
from datetime import datetime, date, time, timedelta

import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from zoneinfo import ZoneInfo

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ENV_FILE = os.path.join(BASE_DIR, "connection_string.env")


load_dotenv(ENV_FILE)

KYIV_TZ = ZoneInfo("Europe/Kyiv")

APP_TITLE = "Warehouse database data control"

ACTION_LIST = [
    "Додати ряд",
    "Додати комірки до ряду",
    "Додати клієнта",
    "Додати категорію",
    "Додати прибуття товару",
    "Додати відбуття товару"
]

SELECT_ACTION_LIST = [
    "Ряди",
    "Комірки ряду",
    "Комірки всіх рядів",
    "Клієнти",
    "Клієнти що мають товар на складі",
    "Історія руху товарів",
    "Товари що перебувають на складі",
    "Товари що вже відбули зі складу",
    "Історія оплат",
    "Топ клієнтів за сумою оплат",
    "Ієрархія категорій",
    "Зведений звіт оплат"
]

class WarehouseDataControllAPP:
    def __init__(self, root):
        self.root = root
        self.root.title(APP_TITLE)
        self.root.state("zoomed")
        self.root.minsize(1050, 700)

        self.select_results = []
        self.conn = None

        self.mode = tk.StringVar(value="SELECT")
        self.selected_action = tk.StringVar()
        self.status = tk.StringVar(
                    value="Підключіться до бази даних"
                )
        self._build_ui()

    def _build_ui(self):
        top = ttk.Frame(self.root, padding=(10, 10, 10, 4))
        top.pack(fill="x")

        self.connect_btn = ttk.Button(
            top,
            text = "Підключитись",
            command = self.connect_to_db
        )
        self.connect_btn.pack(side="left", padx=(0, 15))
        self.next_day_btn = ttk.Button(
            top,
            text="Пройти одну добу",
            command=self.generate_daily_payments,
            state="disabled"
        )
        self.next_day_btn.pack(side="left", padx=(0, 15))

        ttk.Label(
            top,
            textvariable=self.status
        ).pack(side="left")

        mode_frame = ttk.LabelFrame(
            self.root,
            text ="Режим роботи",
            padding=10
        )
        mode_frame.pack(fill="x", padx=10, pady=8)

        self.select_mode_btn = ttk.Radiobutton(
            mode_frame,
            text = "SELECT — перегляд даних",
            variable = self.mode,
            value = "SELECT",
            command = self.on_mode_change,
            state = "disabled"
        )
        self.select_mode_btn.pack(side="left", padx=10)

        self.edit_mode_btn = ttk.Radiobutton(
            mode_frame,
            text = "EDIT — зміна даних",
            variable = self.mode,
            value = "EDIT",
            command = self.on_mode_change,
            state = "disabled"
        )
        self.edit_mode_btn.pack(side="left", padx=10)

        action_frame = ttk.Frame(self.root, padding=(10,5))
        action_frame.pack(fill="x")

        ttk.Label(
            action_frame,
            text = "Оберіть операцію:"
        ).pack(side="left", padx=(0, 10))

        self.action_combo = ttk.Combobox(
            action_frame,
            textvariable = self.selected_action,
            state = "readonly",
            width = 45
        )
        self.action_combo.pack(side="left")

        self.action_combo.bind(
            "<<ComboboxSelected>>",
            self.on_action_change
        )

        self.workspace = ttk.LabelFrame(
            self.root,
            text="Робоча область",
            padding=10
        )
        self.workspace.pack(
            fill="both",
            expand=True,
            padx=10,
            pady=10
        )

        self.on_mode_change()

    def connect_to_db(self):
        database_url = os.getenv("DATABASE_URL")

        if not database_url:
            messagebox.showerror(
                "Помилка",
                "Не знайдено DATABASE_URL у файлі .env"
            )
            return

        try:
            if self.conn is not None and self.conn.closed == 0:
                self.conn.close()

            self.conn = psycopg2.connect(
                database_url,
                sslmode="require",
                connect_timeout=10
            )

            with self.conn.cursor() as cursor:
                cursor.execute("SET TIME ZONE 'Europe/Kyiv';")
                cursor.execute(
                    "SELECT current_database(), current_user;"
                )
                database_name, username = cursor.fetchone()
            self.conn.commit()

            self.status.set(
                f"Підключено: {database_name} | {username}"
            )

            self.connect_btn.config(text="Перепідключитись")

            self.select_mode_btn.config(state="normal")
            self.edit_mode_btn.config(state="normal")
            self.next_day_btn.config(state="normal")

            self.on_mode_change()

            messagebox.showinfo(
                "Підключення",
                "З'єднання з базою даних успішне."
            )

        except psycopg2.Error as error:
            self.conn = None

            self.status.set("Помилка підключення")

            messagebox.showerror(
                "Помилка PostgreSQL",
                str(error)
            )

        except Exception as error:
            self.conn = None

            self.status.set("Помилка підключення")

            messagebox.showerror(
                "Помилка",
                str(error)
            )
    def on_mode_change(self):
        if self.mode.get()  == "SELECT":
            actions = SELECT_ACTION_LIST
            title = "Режим SELECT — перегляд даних"
        else:
            actions = ACTION_LIST
            title = "Режим EDIT — зміна даних"

        self.action_combo["values"] = actions

        self.selected_action.set("")

        self.clear_workspace()

        ttk.Label(
            self.workspace,
            text = title,
            font=("Arial", 13, "bold")
        ).pack(anchor="w", pady=10)

        ttk.Label(
            self.workspace,
            text="Оберіть операцію зі списку вище."
        ).pack(anchor="w")

    def on_action_change(self, event = None):
        action = self.selected_action.get()

        if not action:
            return

        self.clear_workspace()
        
        if self.mode.get() == "EDIT":
            if action == "Додати ряд":
                self.show_add_row_form()

            elif action == "Додати комірки до ряду":
                self.show_add_cells_to_row_form()

            elif action == "Додати клієнта":
                self.show_add_client_form()

            elif action == "Додати категорію":
                self.show_add_categoty_form()

            elif action == "Додати прибуття товару":
                self.show_add_arrivals_form()

            elif action == "Додати відбуття товару":
                self.show_add_departure_form()


            else:
                ttk.Label(
                    self.workspace,
                    text = action
                ).pack(anchor="w")

        else:
            ttk.Label(
                self.workspace,
                text=f"Перегляд: {action}"
            ).pack(anchor="w")
            if action == "Ряди":
                self.show_rows_table()
            elif action == "Комірки ряду":
                self.show_cells_of_row_table()
            elif action == "Комірки всіх рядів":
                self.show_all_cells_table()
            elif action == "Клієнти":
                self.show_clients_table()
            elif action == "Клієнти що мають товар на складі":
                self.show_clients_with_products_table()
            elif action == "Історія руху товарів":
                self.show_movements_history_table()
            elif action == "Товари що перебувають на складі":
                self.show_products_in_warehouse_table()
            elif action == "Товари що вже відбули зі складу":
                self.show_departed_products_table()
            elif action == "Історія оплат":
                self.show_payments_history_table()
            elif action == "Топ клієнтів за сумою оплат":
                self.show_top_clients_by_payments_table()
            elif action == "Ієрархія категорій":
                self.show_category_hierarchy_table()
            elif action == "Зведений звіт оплат":
                self.show_payments_cube_table()

    def show_select_table(self, title, columns, query, empty_message):
        if self.conn is None or self.conn.closed:
            messagebox.showerror("Помилка", "Немає підключення до бази даних.")
            return

        ttk.Label(self.workspace, text=title, font=("Arial", 13, "bold")).pack(anchor="w", pady=(5, 15))

        form = ttk.Frame(self.workspace)
        form.pack(fill="both", expand=True)

        form.rowconfigure(0, weight=1)
        form.columnconfigure(0, weight=1)

        column_ids = tuple(column[0] for column in columns)

        table = ttk.Treeview(form, columns=column_ids, show="headings", selectmode="browse", height=23)

        for column_id, column_title, width, anchor, stretch in columns:
            table.heading(column_id, text=column_title)
            table.column(column_id, width=width, minwidth=60, anchor=anchor, stretch=stretch)

        vertical_scrollbar = ttk.Scrollbar(form, orient="vertical", command=table.yview)
        horizontal_scrollbar = ttk.Scrollbar(form, orient="horizontal", command=table.xview)

        table.configure(yscrollcommand=vertical_scrollbar.set, xscrollcommand=horizontal_scrollbar.set)

        table.grid(row=0, column=0, sticky="nsew")
        vertical_scrollbar.grid(row=0, column=1, sticky="ns")
        horizontal_scrollbar.grid(row=1, column=0, sticky="ew")

        try:
            with self.conn.cursor() as cursor:
                cursor.execute(query)
                rows = cursor.fetchall()

        except psycopg2.Error as error:
            self.conn.rollback()
            messagebox.showerror("Помилка PostgreSQL", str(error))
            return

        if not rows:
            self.status.set(empty_message)
            messagebox.showinfo("Інформація", empty_message)
            return

        for row in rows:
            values = tuple(
                f"{value:.3f}" if isinstance(value, Decimal) and column_id in ("weight", "volume", "product_weight", "product_volume")
                else f"{value:.2f}" if isinstance(value, Decimal)
                else value if value is not None
                else "—"
                for (column_id, *_), value in zip(columns, row)
            )
            table.insert("", "end", values=values)

        self.status.set(f"Завантажено записів: {len(rows)}")

    def show_clients_table(self):
        columns = [
            ("id", "ID клієнта", 100, "center", False),
            ("name", "Назва клієнта", 350, "w", True)
        ]

        query = """
            SELECT id, name
            FROM clients
            ORDER BY name, id;
        """

        self.show_select_table(
            "Список усіх клієнтів",
            columns,
            query,
            "У базі даних поки немає клієнтів."
        )

    def show_clients_with_products_table(self):
        columns = [
            ("id", "ID клієнта", 100, "center", False),
            ("name", "Назва клієнта", 250, "w", True),
            ("products_count", "Кількість товарів", 150, "center", False),
            ("daily_payment", "Оплата за добу", 150, "center", False)
        ]

        query = """
            SELECT
                cl.id,
                cl.name,
                COUNT(p.id) AS products_count,
                SUM(wr.storage_price_per_day) AS daily_payment
            FROM clients cl
            JOIN products p ON p.client_id = cl.id
            JOIN cells c ON c.id = p.cell_id
            JOIN warehouse_rows wr ON wr.id = c.row_id
            WHERE p.cell_id IS NOT NULL
            GROUP BY cl.id, cl.name
            ORDER BY cl.name, cl.id;
        """

        self.show_select_table(
            "Клієнти, які мають товари на складі",
            columns,
            query,
            "Наразі немає клієнтів із товарами на складі."
        )

    def show_movements_history_table(self):
        columns = [
            ("id", "ID руху", 80, "center", False),
            ("operation_id", "ID групової операції", 250, "center", False),
            ("movement_type", "Тип руху", 120, "center", False),
            ("occurred_at", "Дата та час", 160, "center", False),
            ("client_name", "Клієнт", 180, "w", True),
            ("product_id", "ID товару", 90, "center", False),
            ("product_name", "Назва товару", 180, "w", True),
            ("category_name", "Категорія", 150, "w", True),
            ("row_id", "ID ряду", 80, "center", False),
            ("cell_number", "№ комірки", 100, "center", False)
        ]

        query = """
            SELECT
                m.id,
                m.operation_id,
                CASE
                    WHEN m.movement_type = 'arrival' THEN 'Прибуття'
                    WHEN m.movement_type = 'departure' THEN 'Відбуття'
                    ELSE m.movement_type
                END AS movement_type,
                TO_CHAR(m.occurred_at AT TIME ZONE 'Europe/Kyiv', 'DD.MM.YYYY HH24:MI:SS'),
                cl.name,
                p.id,
                p.name,
                cat.name,
                c.row_id,
                c.cell_number
            FROM movements m
            JOIN clients cl ON cl.id = m.client_id
            JOIN products p ON p.id = m.product_id
            LEFT JOIN categories cat ON cat.id = p.category_id
            LEFT JOIN cells c ON c.id = m.cell_id
            ORDER BY m.occurred_at DESC, m.id DESC;
        """

        self.show_select_table(
            "Історія руху товарів",
            columns,
            query,
            "Історія руху товарів поки порожня."
        )

    def show_products_in_warehouse_table(self):
        columns = [
            ("id", "ID товару", 80, "center", False),
            ("name", "Назва товару", 180, "w", True),
            ("client_name", "Клієнт", 180, "w", True),
            ("category_name", "Категорія", 150, "w", True),
            ("row_id", "ID ряду", 80, "center", False),
            ("row_type", "Тип ряду", 180, "w", True),
            ("cell_number", "№ комірки", 100, "center", False),
            ("weight", "Вага (кг)", 100, "center", False),
            ("volume", "Об'єм (м³)", 100, "center", False),
            ("created_at", "Дата прибуття", 160, "center", False)
        ]

        query = """
            SELECT
                p.id,
                p.name,
                cl.name,
                cat.name,
                wr.id,
                CASE
                    WHEN wr.row_type = 'small' THEN 'Ряд для малих товарів'
                    WHEN wr.row_type = 'large' THEN 'Ряд для великих товарів'
                    WHEN wr.row_type = 'refrigerated' THEN 'Ряд з охолодженням'
                    ELSE wr.row_type
                END AS row_type,
                c.cell_number,
                p.weight,
                p.volume,
                TO_CHAR(p.created_at AT TIME ZONE 'Europe/Kyiv', 'DD.MM.YYYY HH24:MI:SS')
            FROM products p
            JOIN clients cl ON cl.id = p.client_id
            JOIN cells c ON c.id = p.cell_id
            JOIN warehouse_rows wr ON wr.id = c.row_id
            LEFT JOIN categories cat ON cat.id = p.category_id
            WHERE p.cell_id IS NOT NULL
            ORDER BY p.created_at DESC, p.id DESC;
        """

        self.show_select_table(
            "Товари, які перебувають на складі",
            columns,
            query,
            "На складі зараз немає товарів."
        )

    def show_departed_products_table(self):
        columns = [
            ("id", "ID товару", 80, "center", False),
            ("name", "Назва товару", 180, "w", True),
            ("client_name", "Клієнт", 180, "w", True),
            ("category_name", "Категорія", 150, "w", True),
            ("row_id", "ID попереднього ряду", 140, "center", False),
            ("cell_number", "№ попередньої комірки", 160, "center", False),
            ("weight", "Вага (кг)", 100, "center", False),
            ("volume", "Об'єм (м³)", 100, "center", False),
            ("departed_at", "Дата відбуття", 160, "center", False)
        ]

        query = """
            SELECT
                p.id,
                p.name,
                cl.name,
                cat.name,
                c.row_id,
                c.cell_number,
                p.weight,
                p.volume,
                TO_CHAR(m.occurred_at AT TIME ZONE 'Europe/Kyiv', 'DD.MM.YYYY HH24:MI:SS')
            FROM products p
            JOIN clients cl ON cl.id = p.client_id
            LEFT JOIN categories cat ON cat.id = p.category_id
            JOIN LATERAL (
                SELECT movement.cell_id, movement.occurred_at
                FROM movements movement
                WHERE movement.product_id = p.id
                  AND movement.movement_type = 'departure'
                ORDER BY movement.occurred_at DESC, movement.id DESC
                LIMIT 1
            ) m ON TRUE
            LEFT JOIN cells c ON c.id = m.cell_id
            WHERE p.cell_id IS NULL
            ORDER BY m.occurred_at DESC, p.id DESC;
        """

        self.show_select_table(
            "Товари, які вже відбули зі складу",
            columns,
            query,
            "У базі даних поки немає товарів, які відбули зі складу."
        )

    def show_payments_history_table(self):
        columns = [
            ("id", "ID оплати", 90, "center", False),
            ("client_id", "ID клієнта", 100, "center", False),
            ("client_name", "Клієнт", 220, "w", True),
            ("payment_date", "Дата оплати", 140, "center", False),
            ("amount", "Сума оплати", 150, "center", False)
        ]

        query = """
            SELECT
                pay.id,
                cl.id,
                cl.name,
                TO_CHAR(pay.payment_date, 'DD.MM.YYYY'),
                pay.amount
            FROM payments pay
            JOIN clients cl ON cl.id = pay.client_id
            ORDER BY pay.payment_date DESC, pay.id DESC;
        """

        self.show_select_table(
            "Історія оплат клієнтів",
            columns,
            query,
            "Історія оплат поки порожня."
        )

    def show_top_clients_by_payments_table(self):
        columns = [
            ("position", "Місце", 80, "center", False),
            ("client_id", "ID клієнта", 100, "center", False),
            ("client_name", "Клієнт", 220, "w", True),
            ("total_amount", "Загальна сума оплат", 180, "center", False),
            ("payments_count", "Кількість оплат", 140, "center", False),
            ("average_amount", "Середня оплата", 150, "center", False),
            ("last_payment", "Остання оплата", 140, "center", False)
        ]

        query = """
            WITH client_totals AS (
                SELECT
                    cl.id AS client_id,
                    cl.name AS client_name,
                    SUM(pay.amount) AS total_amount,
                    COUNT(pay.id) AS payments_count,
                    AVG(pay.amount) AS average_amount,
                    MAX(pay.payment_date) AS last_payment
                FROM clients cl
                JOIN payments pay ON pay.client_id = cl.id
                GROUP BY cl.id, cl.name
            )
            SELECT
                ROW_NUMBER() OVER (ORDER BY total_amount DESC, client_id) AS position,
                client_id,
                client_name,
                total_amount,
                payments_count,
                average_amount,
                TO_CHAR(last_payment, 'DD.MM.YYYY')
            FROM client_totals
            ORDER BY total_amount DESC, client_id
            LIMIT 10;
        """

        self.show_select_table(
            "Топ-10 клієнтів за загальною сумою оплат",
            columns,
            query,
            "Поки немає записів оплат для формування рейтингу."
        )

    def show_category_hierarchy_table(self):
        columns = [
            ("id", "ID категорії", 100, "center", False),
            ("name", "Назва категорії", 200, "w", True),
            ("parent_id", "ID батьківської категорії", 180, "center", False),
            ("category_path", "Повний шлях категорії", 450, "w", True),
            ("depth", "Рівень вкладеності", 140, "center", False)
        ]

        query = """
            WITH RECURSIVE category_tree AS (
                SELECT
                    id,
                    name,
                    parent_id,
                    name::TEXT AS category_path,
                    0 AS depth
                FROM categories
                WHERE parent_id IS NULL

                UNION ALL

                SELECT
                    c.id,
                    c.name,
                    c.parent_id,
                    ct.category_path || ' → ' || c.name,
                    ct.depth + 1
                FROM categories c
                JOIN category_tree ct ON c.parent_id = ct.id
            )
            SELECT id, name, parent_id, category_path, depth
            FROM category_tree
            ORDER BY category_path;
        """

        self.show_select_table(
            "Ієрархія категорій товарів",
            columns,
            query,
            "У базі даних поки немає категорій."
        )

    def show_payments_cube_table(self):
        columns = [
            ("client_name", "Клієнт", 250, "w", True),
            ("payment_year", "Рік", 120, "center", False),
            ("total_amount", "Загальна сума оплат", 200, "center", False),
            ("payments_count", "Кількість оплат", 150, "center", False)
        ]

        query = """
            SELECT
                CASE
                    WHEN GROUPING(cl.name) = 1 THEN 'Усі клієнти'
                    ELSE cl.name
                END AS client_name,
                CASE
                    WHEN GROUPING(EXTRACT(YEAR FROM pay.payment_date)) = 1
                    THEN 'Усі роки'
                    ELSE EXTRACT(YEAR FROM pay.payment_date)::INTEGER::TEXT
                END AS payment_year,
                SUM(pay.amount) AS total_amount,
                COUNT(pay.id) AS payments_count
            FROM payments pay
            JOIN clients cl ON cl.id = pay.client_id
            GROUP BY CUBE (
                cl.name,
                EXTRACT(YEAR FROM pay.payment_date)
            )
            ORDER BY
                GROUPING(cl.name),
                cl.name,
                GROUPING(EXTRACT(YEAR FROM pay.payment_date)),
                EXTRACT(YEAR FROM pay.payment_date);
        """

        self.show_select_table(
            "Зведений звіт оплат за клієнтами та роками",
            columns,
            query,
            "У таблиці оплат поки немає записів."
        )

    def show_all_cells_table(self):

        ttk.Label(
            self.workspace,
            text = "Всі комірки",
            font=("Arial", 13, "bold")
        ).pack(anchor="w", pady=(5, 15))
        form = ttk.Frame(
            self.workspace
        )
        form.pack(fill="both", expand=True)

        form.rowconfigure(0, weight=1)
        form.columnconfigure(0,weight=1)

        self.cells_table = ttk.Treeview(
            form,
            columns=("id", "row_id", "cell_number", "is_occupied"),
            show="headings",
            selectmode="browse",
            height=23
        )

        self.cells_table.heading("id", text = "ID комірки")
        self.cells_table.heading("row_id", text = "ID ряду")
        self.cells_table.heading("cell_number", text = "Номер комірки у ряді")
        self.cells_table.heading("is_occupied", text = "Комірка зайнята")

        self.cells_table.column("id", width=60, stretch=True, anchor="center")
        self.cells_table.column("row_id", width=60, stretch=True, anchor="center")
        self.cells_table.column("cell_number", width=100, stretch=True, anchor="center")
        self.cells_table.column("is_occupied", width=100, stretch=True, anchor="center")

        table_scrollbar = ttk.Scrollbar(
            form, 
            orient="vertical",
            command=self.cells_table.yview
        )
        horizontal_table_scrollbar = ttk.Scrollbar(
            form,
            orient="horizontal",
            command=self.cells_table.xview
        )

        self.cells_table.configure(
            yscrollcommand=table_scrollbar.set,
            xscrollcommand=horizontal_table_scrollbar.set
        )

        self.cells_table.grid(row=0, column=0, sticky="nsew")
        table_scrollbar.grid(row=0,column=1,sticky="ns")
        horizontal_table_scrollbar.grid(row=1,column=0,sticky="ew")

        self.insetr_values_into_cells_table(row_id = None)

        
    
    def show_cells_of_row_table(self):
        if self.conn is None or self.conn.closed:
            messagebox.showerror(
                "Помилка",
                "Немає підключення до бази даних."
            )
            return
        ttk.Label(
            self.workspace,
            text = "Комірки ряду",
            font=("Arial", 13, "bold")
        ).pack(anchor="w", pady=(5, 15))
        form = ttk.Frame(
            self.workspace
        )
        form.pack(fill="both", expand=True)

        form.rowconfigure(0, weight=0)
        form.rowconfigure(1, weight=1)
        form.columnconfigure(0,weight=1)

        try:
            with self.conn.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT id FROM warehouse_rows ORDER BY id
                    """
                )
                all_row_id_list = [row[0] for row in cursor.fetchall()]
        except psycopg2.Error as error:        
            messagebox.showerror(
                "Помилка PostgreSQL",
                str(error)
            )
            return
        if not all_row_id_list:
            messagebox.showwarning(
                "Увага",
                "У базі ще немає рядків складу"
            )
            return

        self.show_cells_row_id_select_value = tk.StringVar()

        self.show_cells_row_id_select_combo = ttk.Combobox(
            form,
            textvariable=self.show_cells_row_id_select_value,
            values= all_row_id_list,
            state="readonly"
        )
        self.show_cells_row_id_select_combo.grid(row=0, column=0, padx=5, pady=5, sticky="n")
        self.show_cells_row_id_select_combo.bind(
            "<<ComboboxSelected>>",
            self.on_show_cells_of_row_id_selected
        )

        self.cells_table = ttk.Treeview(
            form,
            columns=("id", "row_id", "cell_number", "is_occupied"),
            show="headings",
            selectmode="browse",
            height=23
        )

        self.cells_table.heading("id", text = "ID комірки")
        self.cells_table.heading("row_id", text = "ID ряду")
        self.cells_table.heading("cell_number", text = "Номер комірки у ряді")
        self.cells_table.heading("is_occupied", text = "Комірка зайнята")

        self.cells_table.column("id", width=60, stretch=True, anchor="center")
        self.cells_table.column("row_id", width=60, stretch=True, anchor="center")
        self.cells_table.column("cell_number", width=100, stretch=True, anchor="center")
        self.cells_table.column("is_occupied", width=100, stretch=True, anchor="center")

        table_scrollbar = ttk.Scrollbar(
            form, 
            orient="vertical",
            command=self.cells_table.yview
        )
        horizontal_table_scrollbar = ttk.Scrollbar(
            form,
            orient="horizontal",
            command=self.cells_table.xview
        )

        self.cells_table.configure(
            yscrollcommand=table_scrollbar.set,
            xscrollcommand=horizontal_table_scrollbar.set
        )

        self.cells_table.grid(row=1, column=0, sticky="nsew")
        table_scrollbar.grid(row=1,column=1,sticky="ns")
        horizontal_table_scrollbar.grid(row=2,column=0,sticky="ew")

    def on_show_cells_of_row_id_selected(self, event = None):

        row_id = self.show_cells_row_id_select_value.get()

        if not row_id:
           return
        self.insetr_values_into_cells_table(row_id)
        
    
    def insetr_values_into_cells_table(self, row_id):
        if self.conn is None or self.conn.closed:
            messagebox.showerror(
                "Помилка",
                "Немає підключення до бази даних."
            )
            return

        try:
            with self.conn.cursor() as cursor:
                cursor.execute(
                """
                SELECT c.id, c.row_id, c.cell_number,
                    EXISTS (
                        SELECT 1
                        FROM products p
                        WHERE p.cell_id = c.id
                    ) AS is_occupied
                FROM cells c WHERE (%s IS NULL OR c.row_id = %s)
                ORDER BY c.row_id, c.cell_number, c.id;
                """,
                (int(row_id) if row_id is not None else None,
                 int(row_id) if row_id is not None else None)
                )
                cells = cursor.fetchall()

        except psycopg2.Error as error:
            self.conn.rollback()
            messagebox.showerror(
                "Помилка PostgreSQL",
                str(error)
            )
            return

        self.cells_table.delete(*self.cells_table.get_children())

        if not cells:
            messagebox.showinfo(
                "Інформація",
                "У вибраному ряді ще немає комірок."
                if row_id is not None
                else "У базі даних ще немає комірок."
            )
            return

        for cell_id, cell_row_id, cell_number, is_occupied in cells:
            self.cells_table.insert(
                "",
                "end",
                iid=str(cell_id),
                values=(
                    cell_id,
                    cell_row_id,
                    cell_number,
                    "Так" if is_occupied else "Ні"
                )
            )

    def show_rows_table(self):
        if self.conn is None or self.conn.closed:
            messagebox.showerror(
                "Помилка",
                "Немає підключення до бази даних."
            )
            return

        ttk.Label(
            self.workspace,
            text = "Ряди складу",
            font=("Arial", 13, "bold")
        ).pack(anchor="w", pady=(5, 15))
        form = ttk.Frame(
            self.workspace
        )
        form.pack(fill="both",expand=True)

        form.rowconfigure(0, weight=1)
        form.columnconfigure(0, weight=1)

        self.warehouse_rows_table = ttk.Treeview(
            form,
            columns=("id", "row_type", "storage_price_per_day"),
            show="headings",
            selectmode="browse",
            height=23
        )
        self.warehouse_rows_table.heading("id", text="ID ряду")
        self.warehouse_rows_table.heading("row_type", text = "Тип ряду")
        self.warehouse_rows_table.heading("storage_price_per_day", text="Тариф зебрігання за день")

        self.warehouse_rows_table.column("id", width=60, stretch=False, anchor="center")
        self.warehouse_rows_table.column("row_type", width=180, stretch=True, anchor="center")
        self.warehouse_rows_table.column("storage_price_per_day", width=200, stretch=False, anchor="center")

        table_scrollbar = ttk.Scrollbar(
            form, 
            orient="vertical",
            command=self.warehouse_rows_table.yview
        )
        horizontal_table_scrollbar = ttk.Scrollbar(
            form,
            orient="horizontal",
            command=self.warehouse_rows_table.xview
        )

        self.warehouse_rows_table.configure(
            yscrollcommand=table_scrollbar.set,
            xscrollcommand=horizontal_table_scrollbar.set
        )

        self.warehouse_rows_table.grid(row=0, column=0, sticky="nsew")
        table_scrollbar.grid(row=0,column=1,sticky="ns")
        horizontal_table_scrollbar.grid(row=1,column=0,sticky="ew")


        try:
            with self.conn.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT id, row_type, storage_price_per_day FROM warehouse_rows;
                    """
                )
                rows = cursor.fetchall()
        except psycopg2.Error as error:        
            messagebox.showerror(
                "Помилка PostgreSQL",
                str(error)
            )
            return
        if not rows:
            messagebox.showwarning(
                "Увага",
                "У базі ще немає рядків складу"
            )
            return
        self.warehouse_rows_table.delete(
            *self.warehouse_rows_table.get_children()
        )
        row_types = {
            "small": "Ряд для малих товарів",
            "large": "Ряд для великих товарів",
            "refrigerated": "Ряд з охолодженням"
        }
        for row in rows:
            row_id, row_type, storage_price_per_day = row

            self.warehouse_rows_table.insert(
                "",
                "end",
                iid = str(row_id),
                values=(
                    row_id,
                    row_types.get(row_type, row_type),
                    storage_price_per_day
                )

            )
    

    def generate_daily_payments(self):
        if self.conn is None or self.conn.closed:
            messagebox.showerror(
                "Помилка",
                "Немає підключення до бази даних."
            )
            return

        confirm = messagebox.askyesno(
            "Перехід на наступну добу",
            "Перейти на наступну добу та сформувати оплати клієнтів?"
        )

        if not confirm:
            return

        try:
            with self.conn.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT MAX(payment_date)
                    FROM payments;
                    """
                )

                latest_payment_date = cursor.fetchone()[0]

                latest_event = self.get_latest_event_datetime(cursor)

                if latest_payment_date is not None:
                    payment_date = latest_payment_date + timedelta(days=1)

                elif latest_event is not None:
                    payment_date = latest_event.date()

                else:
                    payment_date = datetime.now(KYIV_TZ).date()

                if latest_event is not None and latest_event.date() > payment_date:
                    payment_date = latest_event.date()

                created_count = self.create_payments_for_date(
                    cursor,
                    payment_date
                )

                self.conn.commit()

            self.status.set(
                f"Виконано перехід на "
                f"{(payment_date + timedelta(days=1)).strftime('%d.%m.%Y')}. "
                f"Створено оплат: {created_count}"
            )

            messagebox.showinfo(
                "Добу завершено",
                f"Оплата сформована за дату: "
                f"{payment_date.strftime('%d.%m.%Y')}\n"
                f"Наступна симульована дата: "
                f"{(payment_date + timedelta(days=1)).strftime('%d.%m.%Y')}\n"
                f"Створено записів оплат: {created_count}"
            )

        except Exception as error:
            self.conn.rollback()

            messagebox.showerror(
                "Помилка",
                f"Не вдалося перейти на наступну добу.\n{error}"
            )

    def get_latest_event_datetime(self, cursor):
        cursor.execute(
            """
            SELECT GREATEST(
                (SELECT MAX(occurred_at) FROM movements),
                (SELECT MAX(created_at) FROM products)
            );
            """
        )

        result = cursor.fetchone()[0]

        if result is None:
            return None

        return result.astimezone(KYIV_TZ)

    def create_payments_for_date(self, cursor, payment_date):
        cursor.execute(
            """
            INSERT INTO payments(
                client_id,
                payment_date,
                amount
            )
            SELECT
                p.client_id,
                %s,
            SUM(wr.storage_price_per_day)
            FROM products p
            JOIN cells c ON c.id = p.cell_id
            JOIN warehouse_rows wr ON wr.id = c.row_id
            WHERE p.cell_id IS NOT NULL
            GROUP BY p.client_id
            ON CONFLICT (client_id, payment_date) DO NOTHING;
            """,
            (payment_date,)
        )

        return cursor.rowcount

    def get_operation_datetime(self, cursor):
        latest_event = self.get_latest_event_datetime(cursor)

        cursor.execute(
            """
            SELECT MAX(payment_date)
            FROM payments;
            """
        )

        latest_payment_date = cursor.fetchone()[0]

        current_datetime = datetime.now(KYIV_TZ).replace(microsecond=0)

        if latest_payment_date is not None:
            base_date = latest_payment_date + timedelta(days=1)

        elif latest_event is not None:
            base_date = latest_event.date()

        else:
            base_date = current_datetime.date()

        if latest_event is not None and latest_event.date() > base_date:
            base_date = latest_event.date()

        operation_datetime = datetime.combine(
            base_date,
            current_datetime.timetz()
        )

        if latest_event is not None and operation_datetime <= latest_event:
            self.create_payments_for_date(cursor, base_date)

            next_date = base_date + timedelta(days=1)

            operation_datetime = datetime.combine(
                next_date,
                current_datetime.timetz()
            )

        return operation_datetime

    def show_add_departure_form(self):
        if self.conn is None or self.conn.closed:
            messagebox.showerror(
                "Помилка",
                "Немає підключення до бази даних."
            )
            return

        self.departures_clients_map = {}

        ttk.Label(
            self.workspace,
            text = "Додавання відбуття товарів",
            font=("Arial", 13, "bold")
        ).pack(anchor="w", pady=(5, 15))

        content = ttk.Frame(self.workspace)
        content.pack(fill="both", expand=True)

        content.columnconfigure(0, weight=1)
        content.rowconfigure(0, weight=1)
        

        settings_frame = ttk.LabelFrame(
            content,
            text = "Вибір клієнта",
            padding=10
        )
        settings_frame.grid(row=0,column=0,sticky="ew", pady=(0,10))

        settings_frame.columnconfigure(1, weight=1)

        ttk.Label(
            settings_frame,
            text = "Клієнт:"
        ).grid(row=0, column=0, sticky="w", padx=5, pady=5)

        self.depatures_client_values = tk.StringVar()
        self.departures_client_combo = ttk.Combobox(
            settings_frame,
            textvariable= self.depatures_client_values,
            state="readonly",
            width=40
        )
        self.departures_client_combo.grid(row=0, column=1, sticky="ew", pady=5, padx=5)

        self.departures_client_combo.bind(
            "<<ComboboxSelected>>",
            self.on_departures_client_select
        )
        table_frame = ttk.LabelFrame(
            content,
            text = "Товари клієнта на складі",
            padding=10
        )
        table_frame.grid(row=1, column=0, sticky="nsew")

        table_frame.columnconfigure(0, weight=1)
        table_frame.rowconfigure(0, weight=1)

        self.departures_client_products_tree = ttk.Treeview(
            table_frame,
            columns=(
                "product_name",
                "category",
                "product_id",
                "row_id",
                "row_type",
                "cell_number",
                "weight",
                "volume"
            ),
            show = "headings",
            selectmode="extended",
            height=15
        )

        self.departures_client_products_tree.heading("category", text="Категорія")
        self.departures_client_products_tree.heading("product_id", text="ID товару")
        self.departures_client_products_tree.heading("row_id", text="ID ряду")
        self.departures_client_products_tree.heading("row_type", text="Тип ряду")
        self.departures_client_products_tree.heading("cell_number", text="№ комірки")
        self.departures_client_products_tree.heading("weight", text="Вага (кг)")
        self.departures_client_products_tree.heading("volume", text="Об'єм (м³)")

        self.departures_client_products_tree.column("product_name", width=180, minwidth=120, stretch=True)
        self.departures_client_products_tree.column("category", width=150, minwidth=100, stretch=True)
        self.departures_client_products_tree.column("product_id", width=80, minwidth=70, stretch=False, anchor="center")
        self.departures_client_products_tree.column("row_id", width=70, minwidth=60, stretch=False, anchor="center")
        self.departures_client_products_tree.column("row_type", width=170, minwidth=120, stretch=True)
        self.departures_client_products_tree.column("cell_number", width=90, minwidth=70, stretch=False, anchor="center")
        self.departures_client_products_tree.column("weight" , width=90, minwidth=70, stretch=False, anchor="center")
        self.departures_client_products_tree.column("volume", width=90, minwidth=70, stretch=False, anchor="center")

        vertical_scrollbar = ttk.Scrollbar(
            table_frame,
            orient="vertical",
            command=self.departures_client_products_tree.yview
        )

        horizontal_scrollbar = ttk.Scrollbar(
            table_frame,
            orient="horizontal",
            command=self.departures_client_products_tree.xview
        )

        self.departures_client_products_tree.configure(
            yscrollcommand=vertical_scrollbar.set,
            xscrollcommand=horizontal_scrollbar.set
        )

        self.departures_client_products_tree.grid(row=0, column=0, sticky="nsew")
        vertical_scrollbar.grid(row=0,column=1,sticky="ns")
        horizontal_scrollbar.grid(row=1,column=0,sticky="ew")

        ttk.Button(
            content,
            text="Вилучити вибрані товари",
            command=self.save_departures_operations
        ).grid(row=2,column=0,sticky="ew",pady=(10, 0))

        try:
            with self.conn.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT id, name
                    FROM clients
                    ORDER BY name;
                    """
                )

                clients = cursor.fetchall()

        except psycopg2.Error as error:
            self.conn.rollback()

            messagebox.showerror(
                "Помилка PostgreSQL",
                str(error)
            )
            return

        self.departures_clients_map = {
            client_name: client_id
            for client_id, client_name in clients
        }
        client_names = list(self.departures_clients_map.keys())
        self.departures_client_combo["values"] = client_names
        if not client_names:
            self.departures_client_combo.config(state="disabled")

            messagebox.showinfo(
                "Інформація",
                "У базі даних поки немає клієнтів."
            )

    def on_departures_client_select(self, event=None):
        if self.conn is None or self.conn.closed:
            messagebox.showerror(
                "Помилка",
                "Немає підключення до бази даних."
            )
            return

        client_name = self.depatures_client_values.get()

        client_id = self.departures_clients_map.get(client_name)

        if client_id is None:
            return

        self.departures_client_products_tree.delete(
            *self.departures_client_products_tree.get_children()
        )
        try:
            with self.conn.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT p.id, p.name, cat.name, wr.id, wr.row_type, c.cell_number, p.weight, p.volume
                    FROM products p
                    JOIN cells c ON c.id = p.cell_id
                    JOIN warehouse_rows wr ON wr.id = c.row_id
                    LEFT JOIN categories cat ON cat.id = p.category_id
                    WHERE p.client_id = %s AND p.cell_id IS NOT NULL
                    ORDER BY p.name, p.id;
                    """,
                    (client_id,)
                )
                products = cursor.fetchall()
        except psycopg2.Error as error:
            self.conn.rollback()

            messagebox.showerror(
                "Помилка PostgreSQL",
                str(error)
            )
            return

        row_types = {
            "small": "Ряд для малих товарів",
            "large": "Ряд для великих товарів",
            "refrigerated": "Ряд з охолодженням"
        }

        for product in products:
            (product_id, product_name, category_name, row_id, row_type, cell_number, product_weight, product_volume) = product
            self.departures_client_products_tree.insert(
                "",
                "end",
                iid=str(product_id),
                values=(
                    product_name,
                    category_name or "Не вказано",
                    product_id,
                    row_id,
                    row_types.get(row_type, row_type),
                    cell_number,
                    product_weight if product_weight is not None else "",
                    product_volume if product_volume is not None else ""
                )
            )
        if not products:
            self.status.set(f"У клієнта «{client_name}» немає товарів на складі.")
        else:
            self.status.set(f"Завантажено товарів клієнта: {len(products)}")

    def save_departures_operations(self):
        if self.conn is None or self.conn.closed:
            messagebox.showerror(
                "Помилка",
                "Немає підключення до бази даних."
            )
            return

        client_name = self.depatures_client_values.get()

        client_id = self.departures_clients_map.get(client_name)

        if client_id is None:
            messagebox.showwarning(
                "Перевірка даних",
                "Спочатку виберіть клієнта."
            )
            return

        selected_product_ids = self.departures_client_products_tree.selection()
        if not selected_product_ids:
            messagebox.showwarning(
                "Перевірка даних",
                "Виберіть хоча б один товар для відбуття."
            )
            return
        
        selected_product_ids = [
            int(product_id)
            for product_id in selected_product_ids
        ]

        confirm = messagebox.askyesno(
            "Підтвердження відбуття",
            f"Ви дійсно хочете вилучити зі складу {len(selected_product_ids)} товарів клієнта «{client_name}»?"
        )
        if not confirm:
            return

        new_operation_uuid = str(uuid.uuid4())
        operation_datetime = None

        try:
            with self.conn.cursor() as cursor:
                operation_datetime = self.get_operation_datetime(cursor)
                for product_id in selected_product_ids:
                    cursor.execute(
                        """
                        SELECT cell_id
                        FROM products
                        WHERE id = %s AND client_id = %s AND cell_id IS NOT NULL
                        FOR UPDATE;
                        """,
                        (product_id, client_id)
                    )

                    result = cursor.fetchone()
                    if result is None:
                        raise ValueError(
                        f"Товар з ID {product_id} вже відсутній на складі або належить іншому клієнту.")
                    
                    old_cell_id = result[0]

                    cursor.execute(
                        """
                        UPDATE products
                        SET cell_id = NULL
                        WHERE id = %s AND client_id = %s;
                        """,
                        (product_id, client_id)
                    )
                    
                    cursor.execute(
                        """
                        INSERT INTO movements(
                            operation_id,
                            product_id,
                            client_id,
                            cell_id,
                            movement_type,
                            occurred_at
                        )
                        VALUES(%s,%s,%s,%s,%s,%s)
                        """,
                        (new_operation_uuid, product_id, client_id, old_cell_id, "departure", operation_datetime)
                    )
                self.conn.commit()
        except ValueError as error:
            self.conn.rollback()
            messagebox.showwarning(
                "Операцію не виконано",
                str(error)
            )
            return

        except psycopg2.Error as error:
            self.conn.rollback()

            messagebox.showerror(
                "Помилка PostgreSQL",
                f"Не вдалося виконати відбуття товарів.\n{error}"
            )
            return
        saved_count = len(selected_product_ids)

        self.on_departures_client_select()
        self.status.set(f"Успішно виконано відбуття {saved_count} товарів. ID групи: {new_operation_uuid}")

        messagebox.showinfo(
            "Успішно",
            f"Відбуття товарів успішно виконано.\n"
            f"Кількість товарів: {saved_count}\n"
            f"ID групової операції: {new_operation_uuid}"
        )



    def show_add_arrivals_form(self):
        if self.conn is None or self.conn.closed:
            messagebox.showerror(
                "Помилка",
                "Немає підключення до бази даних."
            )
            return

        self.pending_arrivals = []
        
        self.add_arrivals_cell_map = {}

        ttk.Label(
            self.workspace,
            text = "Додавання прибуття товарів",
            font=("Arial", 13, "bold")
        ).pack(anchor="w", pady=(5, 15))

        content = ttk.Frame(self.workspace)
        content.pack(fill="both", expand=True)
        content.rowconfigure(0, weight=0)
        content.rowconfigure(1, weight=1)
        content.rowconfigure(2, weight=0)
        content.columnconfigure(0, weight=1)
        content.columnconfigure(1, weight=3)

        tree_frame = ttk.LabelFrame(
                content,
                text = "Дерево категорій",
                padding = 10
            )
        tree_frame.grid(row=0, column=0, rowspan=3, sticky="nsew", padx=(0, 10))

        settings_frame = ttk.LabelFrame(
            content,
            text = "Налаштування",
            padding=10
        )
        settings_frame.grid(row=0, column=1, sticky="nsew")

        table_frame = ttk.LabelFrame(
            content,
            text = "Операції",
            padding=10
        )
        table_frame.grid(row=1, column=1, sticky="nsew", padx=(0, 10))

        ttk.Button(
            content,
            text = "Виконати всі операції",
            command=self.save_all_add_arrivals_operations
    
        ).grid(row=2, column=1, sticky="ew", padx=(0, 10), pady=(8, 0))

        tree_frame.columnconfigure(0, weight=1)
        tree_frame.rowconfigure(0, weight=1)

        self.category_tree_add_arrivals = ttk.Treeview(
            tree_frame,
            columns=("category_id",),
            show="tree",
            selectmode="browse"
)

        self.category_tree_add_arrivals.column(
            "#0",
            width=500,
            minwidth=150,
            stretch=False
        )

        tree_scrollbar = ttk.Scrollbar(
            tree_frame,
            orient="vertical",
            command=self.category_tree_add_arrivals.yview
        )

        tree_horizontal_scrollbar = ttk.Scrollbar(
            tree_frame,
            orient="horizontal",
            command=self.category_tree_add_arrivals.xview
        )

        self.category_tree_add_arrivals.configure(
            yscrollcommand=tree_scrollbar.set,
            xscrollcommand=tree_horizontal_scrollbar.set
        )

        self.category_tree_add_arrivals.grid(row=0,column=0,sticky="nsew")

        tree_scrollbar.grid(row=0,column=1,sticky="ns")

        tree_horizontal_scrollbar.grid(row=1,column=0,sticky="ew")

        self.category_tree_add_arrivals.bind(
            "<<TreeviewSelect>>",
            self.on_category_tree_add_arrivals_select
        )

        try:
            with self.conn.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT id, row_type
                    FROM warehouse_rows
                    ORDER BY id;
                    """
                )

                rows = cursor.fetchall()

                self.add_arrivals_rows_by_type = {
                    "small": [],
                    "large": [],
                    "refrigerated": []
                }

                for row_id, row_type in rows:
                    self.add_arrivals_rows_by_type[row_type].append(row_id)
        except psycopg2.Error as error:
            messagebox.showerror(
                "Помилка PostgreSQL",
                str(error)
            )
            return
        if not rows:
            messagebox.showinfo(
                "Інформація",
                "У базі даних поки немає жодного ряду."
            )
            return

        try:
            with self.conn.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT id, name
                    FROM clients
                    ORDER BY name;
                    """
                )

                clients = cursor.fetchall()

                self.add_arrivals_clients_map = {
                    client_name: client_id
                    for client_id, client_name in clients
                }

                all_client_names_list = [
                    client_name
                    for client_id, client_name in clients
                ]
        except psycopg2.Error as error:
            messagebox.showerror(
                "Помилка PostgreSQL",
                str(error)
            )
            return
        if not all_client_names_list:
            messagebox.showinfo(
                "Інформація",
                "У базі даних поки немає жодного клієнта."
            )
            return
        
        settings_frame.columnconfigure(0, weight=1)
        settings_frame.columnconfigure(1, weight=2)
        settings_frame.columnconfigure(2, weight=1)

        ttk.Label(
            settings_frame,
            text = "Назва товару:"
        ).grid(row=0, column=0, sticky="w", padx=5, pady=8)

        self.product_name_add_arrivals_entry = ttk.Entry(
            settings_frame,
            width=35
        )
        self.product_name_add_arrivals_entry.grid(row=0, column=1,sticky="ew", padx=5, pady=8)

        ttk.Label(
            settings_frame,
            text = "Категорія товару:"
        ).grid(row=1, column=0, sticky="w", padx=5, pady=8)

        self.select_category_add_arrivals_label = ttk.Label(
            settings_frame,
            text = "Не вибрано"
        )
        self.select_category_add_arrivals_label.grid(row=1, column=1,sticky="ew", padx=5, pady=8)

        ttk.Label(
            settings_frame,
            text = "Клієнт:"
        ).grid(row=2, column=0, sticky="w", padx=5, pady=8)

        self.add_arrivals_client_name_value = tk.StringVar()

        self.add_arrivals_client_name_combo = ttk.Combobox(
            settings_frame,
            textvariable = self.add_arrivals_client_name_value,
            values = all_client_names_list,
            state="readonly"
        )
        self.add_arrivals_client_name_combo.grid(row=2, column=1,sticky="ew", padx=5, pady=8)

        ttk.Label(
            settings_frame,
            text = "Ряд:"
        ).grid(row=3, column=0, sticky="w", padx=5, pady=8)

        self.add_arrivals_row_id_value = tk.StringVar()

        self.add_arrivals_row_id_combo = ttk.Combobox(
            settings_frame,
            textvariable= self.add_arrivals_row_id_value,
            values = [],
            state="disabled"
        )
        self.add_arrivals_row_id_combo.grid(row=3, column=1,sticky="ew", padx=5, pady=8)

        self.add_arrivals_row_id_combo.bind(
            "<<ComboboxSelected>>",
            self.on_add_arrivals_row_select
        )

        ttk.Label(
            settings_frame,
            text =  "Тип вибраного ряду:"
        ).grid(row=4, column=0, sticky="w", padx=5, pady=8)

        self.add_arrivals_row_type_label = ttk.Label(
            settings_frame,
            text = "Ряд не вибрано"
        )
        self.add_arrivals_row_type_label.grid(row=4, column=1,sticky="ew", padx=5, pady=8)

        ttk.Label(
            settings_frame,
            text = "Комірка:"
        ).grid(row=5, column=0, sticky="w", padx=5, pady=8)

        self.add_arrivals_cell_number_combo = ttk.Combobox(
            settings_frame,
            state = "disabled"
        )
        self.add_arrivals_cell_number_combo.grid(row=5, column=1,sticky="ew", padx=5, pady=8)

        ttk.Button(
            settings_frame,
            text="Додати операцію",
            command=self.add_arrival_to_table
        ).grid(row=6,column=0,columnspan=2,sticky="ew",padx=5,pady=(15,5))

        ttk.Label(
            settings_frame,
            text = "Вага товару (кг)"
        ).grid(row=0,column=2,sticky="ew", padx=5, pady=8)

        self.add_arrivals_product_weight_entry = ttk.Entry(
            settings_frame,
            width=35
        )
        self.add_arrivals_product_weight_entry.grid(row=1,column=2,sticky="ew", padx=5, pady=8)

        ttk.Label(
            settings_frame,
            text = "Об'єм товару (м³)"
        ).grid(row=2,column=2,sticky="ew", padx=5, pady=8)

        self.add_arrivals_product_volume_entry = ttk.Entry(
            settings_frame,
            width=35
        )
        self.add_arrivals_product_volume_entry.grid(row=3,column=2,sticky="ew", padx=5, pady=8)

        self.arrivals_operations_tree = ttk.Treeview(
            table_frame,
            columns=(
                "product_name",
                "category",
                "client",
                "row_id",
                "row_type",
                "cell_number",
                "product_weight",
                "product_volume"
            ),
            show="headings",
            selectmode="browse",
            height=10
        )
        self.arrivals_operations_tree.heading("product_name", text="Назва товару")
        self.arrivals_operations_tree.heading("category", text="Категорія")
        self.arrivals_operations_tree.heading("client", text="Клієнт")
        self.arrivals_operations_tree.heading("row_id", text="ID ряду")
        self.arrivals_operations_tree.heading("row_type", text="Тип ряду")
        self.arrivals_operations_tree.heading("cell_number", text="№ комірки")
        self.arrivals_operations_tree.heading("product_weight", text="Вага")
        self.arrivals_operations_tree.heading("product_volume", text="Об'єм")

        self.arrivals_operations_tree.column("product_name", width=180, minwidth=120, stretch=True)
        self.arrivals_operations_tree.column("category", width=150, minwidth=100, stretch=True)
        self.arrivals_operations_tree.column("client", width=150, minwidth=100, stretch=True)
        self.arrivals_operations_tree.column("row_id", width=70, minwidth=60, stretch=False, anchor="center")
        self.arrivals_operations_tree.column("row_type", width=170, minwidth=120, stretch=True)
        self.arrivals_operations_tree.column("cell_number", width=90, minwidth=70, stretch=False, anchor="center")
        self.arrivals_operations_tree.column("product_weight", width=90, minwidth=70, stretch=False, anchor="center")
        self.arrivals_operations_tree.column("product_volume", width=90, minwidth=70, stretch=False, anchor="center")

        table_frame.columnconfigure(0, weight=1)
        table_frame.rowconfigure(0, weight=1)

        operations_scrollbar = ttk.Scrollbar(
            table_frame,
            orient="vertical",
            command=self.arrivals_operations_tree.yview
        )
        

        operations_horizontal_scrollbar = ttk.Scrollbar(
            table_frame,
            orient="horizontal",
            command=self.arrivals_operations_tree.xview
        )

        self.arrivals_operations_tree.configure(
            yscrollcommand=operations_scrollbar.set,
            xscrollcommand=operations_horizontal_scrollbar.set
        )

        self.arrivals_operations_tree.grid(row=0,column=0,sticky="nsew")

        operations_scrollbar.grid(row=0,column=1,sticky="ns")

        operations_horizontal_scrollbar.grid(row=1,column=0,sticky="ew")

        self.refresh_add_arrivals_category_tree()

    def save_all_add_arrivals_operations(self):
        if self.conn is None or self.conn.closed:
            messagebox.showerror(
                "Помилка",
                "Немає підключення до бази даних."
            )
            return
        if not self.pending_arrivals:
            messagebox.showwarning(
                "Перевірка даних",
                "Немає підготовлених операцій для виконання."
            )
            return

        new_operation_uuid = str(uuid.uuid4())
        operation_datetime = None

        try:
            with self.conn.cursor() as cursor:
                operation_datetime = self.get_operation_datetime(cursor)
                for operation in self.pending_arrivals:
                    cursor.execute(
                        """
                        INSERT INTO products(
                            client_id,
                            category_id,
                            cell_id,
                            name,
                            created_at
                        )
                        VALUES(%s,%s,%s,%s,%s)
                        RETURNING id;
                        """,
                        (operation["client_id"], operation["category_id"], operation["cell_id"], operation["product_name"], operation_datetime)
                    )
                    product_id = cursor.fetchone()[0]

                    if operation["product_weight"] is not None:
                        cursor.execute(
                            """
                            UPDATE products
                            SET weight = %s
                            WHERE id = %s;
                            """,
                            (operation["product_weight"], product_id)
                        )

                    if operation["product_volume"] is not None:
                        cursor.execute(
                            """
                            UPDATE products
                            SET volume = %s
                            WHERE id = %s;
                            """,
                            (operation["product_volume"], product_id)
                        )

                    cursor.execute(
                        """
                        INSERT INTO movements(
                            operation_id,
                            product_id,
                            client_id,
                            cell_id,
                            movement_type,
                            occurred_at
                        )
                        VALUES(%s,%s,%s,%s,%s,%s);
                        """,
                        (new_operation_uuid, product_id, operation["client_id"], operation["cell_id"], "arrival", operation_datetime)
                    )
                self.conn.commit()

        except psycopg2.Error as error:
            self.conn.rollback()

            messagebox.showerror(
                "Помилка PostgreSQL",
                f"Не вдалося виконати операції.\n{error}"
            )
            return

        saved_count = len(self.pending_arrivals)

        self.pending_arrivals.clear()

        self.arrivals_operations_tree.delete(
            *self.arrivals_operations_tree.get_children()
        )
        self.add_arrivals_product_volume_entry.delete(0, tk.END)
        self.add_arrivals_product_weight_entry.delete(0, tk.END)

        self.on_add_arrivals_row_select()

        self.status.set(
            f"Успішно виконано {saved_count} операцій. "
            f"ID групи: {new_operation_uuid}"
        )

        messagebox.showinfo(
            "Успішно",
            f"Додано товарів: {saved_count}\n"
            f"ID групової операції: {new_operation_uuid}"
        )

        

    def add_arrival_to_table(self):
        if self.conn is None or self.conn.closed:
            messagebox.showerror(
                "Помилка",
                "Немає підключення до бази даних."
            )
            return

        product_name = self.product_name_add_arrivals_entry.get().strip()

        if not product_name:
            messagebox.showwarning(
                "Перевірка даних",
                "Введіть назву товару."
            )
            return

        if len(product_name) > 200:
            messagebox.showwarning(
                "Перевірка даних",
                "Назва товару не повинна перевищувати 200 символів."
            )
            return

        category_id = getattr(
            self,
            "add_arrivals_selected_category_id",
            None
        )

        if category_id is None:
            messagebox.showwarning(
                "Перевірка даних",
                "Виберіть категорію товару."
            )
            return

        client_name = self.add_arrivals_client_name_value.get()

        if client_name not in self.add_arrivals_clients_map:
            messagebox.showwarning(
                "Перевірка даних",
                "Виберіть клієнта."
            )
            return

        client_id = self.add_arrivals_clients_map[client_name]

        row_id_text = self.add_arrivals_row_id_value.get()

        if not row_id_text:
            messagebox.showwarning(
                "Перевірка даних",
                "Виберіть ряд."
            )
            return

        try:
            row_id = int(row_id_text)
        except ValueError:
            messagebox.showwarning(
                "Перевірка даних",
                "Некоректний ID ряду."
            )
            return

        cell_number = self.add_arrivals_cell_number_combo.get()

        if not cell_number:
            messagebox.showwarning(
                "Перевірка даних",
                "Виберіть комірку."
            )
            return

        cell_id = self.add_arrivals_cell_map.get(cell_number)

        if cell_id is None:
            messagebox.showwarning(
                "Перевірка даних",
                "Вибрана комірка більше недоступна. Оновіть її список."
            )
            self.on_add_arrivals_row_select()
            return

        reserved_cell_ids = {
            operation["cell_id"]
            for operation in self.pending_arrivals
        }

        if cell_id in reserved_cell_ids:
            messagebox.showwarning(
                "Перевірка даних",
                "Ця комірка вже використовується в іншій підготовленій операції."
            )
            self.on_add_arrivals_row_select()
            return

        
        try:
            with self.conn.cursor() as cursor:
                cursor.execute(
                    """
                    WITH RECURSIVE ancestors AS (
                        SELECT id, parent_id, row_type
                        FROM categories
                        WHERE id = %s

                        UNION ALL

                        SELECT c.id, c.parent_id, c.row_type
                        FROM categories c
                        JOIN ancestors a ON a.parent_id = c.id
                    )
                    SELECT
                        wr.row_type,
                        a.row_type,
                        ce.cell_number,
                        NOT EXISTS (
                            SELECT 1
                            FROM products p
                            WHERE p.cell_id = ce.id
                        )
                    FROM warehouse_rows wr
                    JOIN cells ce ON ce.row_id = wr.id
                    CROSS JOIN ancestors a
                    WHERE wr.id = %s
                      AND ce.id = %s
                      AND a.parent_id IS NULL;
                    """,
                    (category_id, row_id, cell_id)
                )

                validation_result = cursor.fetchone()

        except psycopg2.Error as error:
            self.conn.rollback()

            messagebox.showerror(
                "Помилка PostgreSQL",
                str(error)
            )
            return

        if validation_result is None:
            messagebox.showwarning(
                "Перевірка даних",
                "Не вдалося підтвердити відповідність категорії, ряду та комірки."
            )
            self.on_add_arrivals_row_select()
            return

        row_type, category_row_type, actual_cell_number, is_free = validation_result

        if row_type != category_row_type:
            messagebox.showwarning(
                "Перевірка даних",
                "Тип ряду не відповідає типу вибраної категорії."
            )
            return

        if not is_free:
            messagebox.showwarning(
                "Перевірка даних",
                "Ця комірка вже зайнята в базі даних."
            )
            self.on_add_arrivals_row_select()
            return

        row_types = {
            "small": "Ряд для малих товарів",
            "large": "Ряд для великих товарів",
            "refrigerated": "Ряд з охолодженням"
        }

        category_name = self.category_tree_add_arrivals.item(
            str(category_id),
            "text"
        )

        product_weight_text = self.add_arrivals_product_weight_entry.get().strip()
        if product_weight_text:
            try:
                product_weight = Decimal(product_weight_text.replace(",", "."))
    
                if not product_weight.is_finite() or product_weight < 0:
                    raise ValueError
    
                decimal_places = max(0, -product_weight.as_tuple().exponent)
    
                if decimal_places > 3:
                    messagebox.showwarning(
                        "Перевірка даних",
                        "Вага повина містити не більше трьох знаків після коми."
                    )
                    return
                if product_weight > Decimal("9999999.999"):
                    messagebox.showwarning(
                        "Перевірка даних",
                        "Значення ваги завелике."
                    )
                    return
            except (InvalidOperation, ValueError):
                messagebox.showwarning(
                    "Перевірка даних",
                    "Введіть коректну невід'ємну вагу."
                )
                return
        else: product_weight = None

        product_volume_text = self.add_arrivals_product_volume_entry.get().strip()
        if product_volume_text:
            try:
                product_volume = Decimal(product_volume_text.replace(",", "."))
    
                if not product_volume.is_finite() or product_volume < 0:
                    raise ValueError
    
                decimal_places = max(0, -product_volume.as_tuple().exponent)
    
                if decimal_places > 3:
                    messagebox.showwarning(
                        "Перевірка даних",
                        "Об'єм повинен містити не більше трьох знаків після коми."
                    )
                    return
                if product_volume > Decimal("9999999.999"):
                    messagebox.showwarning(
                        "Перевірка даних",
                        "Значення об'єму завелике."
                    )
                    return
            except (InvalidOperation, ValueError):
                messagebox.showwarning(
                    "Перевірка даних",
                    "Введіть коректний невід'ємний об'єм."
                )
                return
        else: product_volume = None
        operation = {
            "product_name": product_name,
            "category_id": category_id,
            "category_name": category_name,
            "client_id": client_id,
            "client_name": client_name,
            "row_id": row_id,
            "row_type": row_type,
            "row_type_name": row_types.get(row_type, row_type),
            "cell_id": cell_id,
            "cell_number": actual_cell_number,
            "product_weight":product_weight,
            "product_volume":product_volume
        }

        self.pending_arrivals.append(operation)

        self.arrivals_operations_tree.insert(
            "",
            "end",
            values=(
                product_name,
                category_name,
                client_name,
                row_id,
                row_types.get(row_type, row_type),
                actual_cell_number,
                product_weight,
                product_volume
            )
        )

        self.product_name_add_arrivals_entry.delete(0, tk.END)
        self.add_arrivals_product_weight_entry.delete(0, tk.END)
        self.add_arrivals_product_volume_entry.delete(0, tk.END)

        self.on_add_arrivals_row_select()

        self.status.set(
            f"Додано підготовлену операцію. Кількість: {len(self.pending_arrivals)}"
        )

    def on_category_tree_add_arrivals_select(self, event=None):
        selected_items = self.category_tree_add_arrivals.selection()

        if not selected_items:
            self.add_arrivals_selected_category_id = None

            self.select_category_add_arrivals_label.config(text = "Не вибрано")
            self.add_arrivals_row_id_value.set("")
            self.add_arrivals_row_id_combo["values"] = []
            self.add_arrivals_row_id_combo.config(state="disabled")

            self.add_arrivals_row_type_label.config(text="Ряд не вибрано")

            self.add_arrivals_cell_number_combo.set("")
            self.add_arrivals_cell_number_combo["values"] = []
            self.add_arrivals_cell_number_combo.config(state="disabled")

            self.add_arrivals_cell_map = {}
            return

        selected_category_id = int(selected_items[0])

        selected_category_name = self.category_tree_add_arrivals.item(
            selected_items[0],
            "text"
        )

        self.add_arrivals_selected_category_id = selected_category_id

        self.select_category_add_arrivals_label.config(text = selected_category_name)

        try:
            with self.conn.cursor() as cursor:
                cursor.execute(
                    """
                    WITH RECURSIVE ancestors AS (
                        SELECT id, parent_id, row_type
                        FROM categories
                        WHERE id = %s

                        UNION ALL

                        SELECT c.id, c.parent_id, c.row_type
                        FROM categories c
                        JOIN ancestors a ON a.parent_id = c.id
                    )
                    SELECT row_type
                    FROM ancestors
                    WHERE parent_id IS NULL;
                    """,
                    (selected_category_id,)
                )

                result = cursor.fetchone()

                if result is None:
                    raise ValueError("Не вдалося визначити тип категорії.")

                category_row_type = result[0]

        except (psycopg2.Error, ValueError) as error:
            self.conn.rollback()

            messagebox.showerror(
                "Помилка",
                str(error)
            )
            return

        self.add_arrivals_row_id_value.set("")
        self.add_arrivals_cell_number_combo.set("")
        self.add_arrivals_cell_number_combo["values"] = []
        self.add_arrivals_cell_number_combo.config(state="disabled")
        self.add_arrivals_cell_map = {}

        compatible_rows = self.add_arrivals_rows_by_type.get(
            category_row_type,
            []
        )

        self.add_arrivals_row_id_combo["values"] = compatible_rows

        if compatible_rows:
            self.add_arrivals_row_id_combo.config(state="readonly")
        else:
            self.add_arrivals_row_id_combo.config(state="disabled")

            messagebox.showinfo(
                "Інформація",
                "Для вибраної категорії немає рядів відповідного типу."
            )

    def on_add_arrivals_row_select(self, event=None):
        row_id = self.add_arrivals_row_id_value.get()

        self.add_arrivals_cell_number_combo.set("")
        self.add_arrivals_cell_number_combo["values"] = []
        self.add_arrivals_cell_number_combo.config(state="disabled")
        self.add_arrivals_cell_map = {}

        self.add_arrivals_row_type_label.config(
            text="Ряд не вибрано"
        )

        if not row_id:
            return

        try:
            with self.conn.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT row_type
                    FROM warehouse_rows
                    WHERE id = %s;
                    """,
                    (row_id,)
                )

                result = cursor.fetchone()

                if result is None:
                    messagebox.showwarning(
                        "Перевірка даних",
                        "Вибраний ряд більше не існує."
                    )
                    return

                row_type = result[0]

                cursor.execute(
                    """
                    SELECT c.id, c.cell_number
                    FROM cells c
                    LEFT JOIN products p ON p.cell_id = c.id
                    WHERE c.row_id = %s
                      AND p.id IS NULL
                    ORDER BY c.cell_number;
                    """,
                    (row_id,)
                )

                available_cells = cursor.fetchall()

        except psycopg2.Error as error:
            self.conn.rollback()

            messagebox.showerror(
                "Помилка PostgreSQL",
                str(error)
            )
            return

        row_types = {
            "small": "Ряд для малих товарів",
            "large": "Ряд для великих товарів",
            "refrigerated": "Ряд з охолодженням"
        }

        self.add_arrivals_row_type_label.config(
            text=row_types.get(row_type, "Невідомий тип")
        )

        reserved_cell_ids = {
            operation["cell_id"]
            for operation in self.pending_arrivals
        }

        available_cells = [
            (cell_id, cell_number)
            for cell_id, cell_number in available_cells
            if cell_id not in reserved_cell_ids
        ]

        self.add_arrivals_cell_map = {
            str(cell_number): cell_id
            for cell_id, cell_number in available_cells
        }
        cell_numbers = list(self.add_arrivals_cell_map.keys())


        self.add_arrivals_cell_number_combo["values"] = cell_numbers

        if cell_numbers:
            self.add_arrivals_cell_number_combo.config(state="readonly")
        else:
            self.add_arrivals_cell_number_combo.config(state="disabled")

    def refresh_add_arrivals_category_tree(self):
        if self.conn is None or self.conn.closed:
            messagebox.showerror(
                "Помилка",
                "Немає підключення до бази даних."
            )
            return

        try:
            with self.conn.cursor() as cursor:
                cursor.execute(
                """
                WITH RECURSIVE category_tree AS (

                    SELECT
                        id,
                        name,
                        parent_id,
                        ARRAY[id] AS sort_path
                    FROM categories
                    WHERE parent_id IS NULL

                    UNION ALL

                    SELECT
                        c.id,
                        c.name,
                        c.parent_id,
                        ct.sort_path || c.id
                    FROM categories c
                    JOIN category_tree ct
                        ON c.parent_id = ct.id
                )

                SELECT
                    id,
                    name,
                    parent_id
                FROM category_tree
                ORDER BY sort_path;
                """
                )

                categories = cursor.fetchall()

        except psycopg2.Error as error:
            self.conn.rollback()

            messagebox.showerror(
                "Помилка PostgreSQL",
                str(error)
            )
            return

        self.category_tree_add_arrivals.delete(
            *self.category_tree_add_arrivals.get_children()
        )

        for category_id, category_name, parent_id in categories:
            parent_item = "" if parent_id is None else str(parent_id)

            self.category_tree_add_arrivals.insert(
                parent_item,
                "end",
                iid = str(category_id),
                text = category_name,
                open = True
            )
        if not categories:
            messagebox.showinfo(
                "Інформація",
                "У базі даних поки немає категорій."
        )

    def show_add_categoty_form(self):
        if self.conn is None or self.conn.closed:
            messagebox.showerror(
                "Помилка",
                "Немає підключення до бази даних."
            )
            return

        self.selected_parent_category_id = None

        ttk.Label(
                    self.workspace,
                    text = "Додавання нової категорії",
                    font=("Arial", 13, "bold")
                ).pack(anchor="w", pady=(5, 15))

        content = ttk.Frame(self.workspace)
        content.pack(fill="both", expand=True)

        content.columnconfigure(0, weight=3)
        content.columnconfigure(1, weight=2)
        content.rowconfigure(0, weight=1)

        tree_frame = ttk.LabelFrame(
            content,
            text = "Дерево категорій",
            padding = 10
        )
        tree_frame.grid(row=0, column=0, sticky="nsew", padx=(0, 10))

        form_frame = ttk.LabelFrame(
            content,
            text = "Нова категорія",
            padding = 10
        )
        form_frame.grid(row=0, column=1, sticky="nsew")

        self.category_tree = ttk.Treeview(
            tree_frame,
            columns = ("category_id",),
            show="tree",
            selectmode="browse"
        )
        self.category_tree.column(
            "#0",
            width = 400,
            stretch = True
        )
        self.category_tree.pack(
            side="left",
            fill="both",
            expand=True
        )

        tree_scrollbar = ttk.Scrollbar(
            tree_frame,
            orient="vertical",
            command=self.category_tree.yview
        )
        tree_scrollbar.pack(side="right", fill="y")

        self.category_tree.configure(
            yscrollcommand=tree_scrollbar.set
        )

        self.category_tree.bind(
            "<<TreeviewSelect>>",
            self.on_category_tree_select
        )

        ttk.Label(
            form_frame,
            text = "Назва нової категорії:"
        ).pack(anchor="w", pady=(5, 5))

        self.new_category_name_entry = ttk.Entry(
            form_frame,
            width=35
        )
        self.new_category_name_entry.pack(
            fill="x",
            pady=(0, 15)
        )

        ttk.Label(
            form_frame,
            text = "Батьківська категорія:"
        ).pack(anchor="w", pady=(5, 5))
        self.selected_parent_category_label = ttk.Label(
            form_frame,
            text="Не вибрано",
            wraplength=300
        )
        self.selected_parent_category_label.pack(
            anchor="w",
            pady=(0, 15)
        )

        ttk.Button(
            form_frame,
            text = "Додати категорію",
            command = self.save_new_category
        ).pack(anchor="w", pady=5)

        self.refresh_category_tree()

    def refresh_category_tree(self):
        if self.conn is None or self.conn.closed:
            messagebox.showerror(
                "Помилка",
                "Немає підключення до бази даних."
            )
            return

        try:
            with self.conn.cursor() as cursor:
                cursor.execute(
                """
                WITH RECURSIVE category_tree AS (

                    SELECT
                        id,
                        name,
                        parent_id,
                        ARRAY[id] AS sort_path
                    FROM categories
                    WHERE parent_id IS NULL

                    UNION ALL

                    SELECT
                        c.id,
                        c.name,
                        c.parent_id,
                        ct.sort_path || c.id
                    FROM categories c
                    JOIN category_tree ct
                        ON c.parent_id = ct.id
                )

                SELECT
                    id,
                    name,
                    parent_id
                FROM category_tree
                ORDER BY sort_path;
                """
                )

                categories = cursor.fetchall()

        except psycopg2.Error as error:
            self.conn.rollback()

            messagebox.showerror(
                "Помилка PostgreSQL",
                str(error)
            )
            return

        self.category_tree.delete(
            *self.category_tree.get_children()
        )

        for category_id, category_name, parent_id in categories:
            parent_item = "" if parent_id is None else str(parent_id)

            self.category_tree.insert(
                parent_item,
                "end",
                iid = str(category_id),
                text = category_name,
                open = True
            )
        if not categories:
            messagebox.showinfo(
                "Інформація",
                "У базі даних поки немає категорій."
        )

    def on_category_tree_select(self, event=None):

        selected_items = self.category_tree.selection()

        if not selected_items:
            self.selected_parent_category_id = None

            self.selected_parent_category_label.config(text = "Не вибрано")
            return

        selected_category_id = selected_items[0]

        selected_category_name = self.category_tree.item(
            selected_category_id,
            "text"
        )

        self.selected_parent_category_id = int(selected_category_id)

        self.selected_parent_category_label.config(text = selected_category_name)

    def save_new_category(self):
        if self.conn is None or self.conn.closed:
            messagebox.showerror(
                "Помилка",
                "Немає підключення до бази даних."
            )
            return
        
        new_category_name = self.new_category_name_entry.get().strip()

        if not new_category_name:
            messagebox.showwarning(
                "Перевірка даних",
                "Введіть назву категорії."
            )
            return

        if len(new_category_name) > 150:
            messagebox.showwarning(
                "Перевірка даних",
                "Назва категорії не повинна перевищувати 150 символів."
            )
            return

        if self.selected_parent_category_id is None:
            messagebox.showwarning(
                "Перевірка даних",
                "Виберіть батьківську категорію з дерева."
            )
            return

        try:
            with self.conn.cursor() as cursor:

                cursor.execute(
                    """
                    SELECT EXISTS(
                        SELECT 1
                        FROM categories
                        WHERE parent_id = %s
                        AND LOWER(TRIM(name)) = LOWER(%s)
                    );
                    """,
                    (
                        self.selected_parent_category_id,
                        new_category_name
                    )
                )

                category_exists = cursor.fetchone()[0]

                if category_exists:
                    self.conn.rollback()

                    messagebox.showwarning(
                        "Перевірка даних",
                        "Категорія з такою назвою вже існує "
                        "у вибраній батьківській категорії."
                    )
                    return

                cursor.execute(
                    """
                    INSERT INTO categories(
                        name,
                        parent_id
                    )
                    VALUES(%s, %s)
                    RETURNING id;
                    """,
                    (
                        new_category_name,
                        self.selected_parent_category_id
                    )
                )

                new_category_id = cursor.fetchone()[0]

            self.conn.commit()

        except psycopg2.errors.UniqueViolation:
            self.conn.rollback()

            messagebox.showwarning(
                "Перевірка даних",
                "Категорія з такою назвою вже існує "
                "у вибраній батьківській категорії."
            )
            return

        except psycopg2.Error as error:
            self.conn.rollback()

            messagebox.showerror(
                "Помилка PostgreSQL",
                str(error)
            )
            return
        
        messagebox.showinfo(
            "Успішно",
            f"Категорію успішно додано.\n"
            f"ID нової категорії: {new_category_id}"
        )

        self.status.set(
            f"Додано категорію з ID {new_category_id}"
        )

        self.new_category_name_entry.delete(0, tk.END)

        self.refresh_category_tree()

        new_category_item = str(new_category_id)

        self.category_tree.selection_set(new_category_item)
        self.category_tree.focus(new_category_item)
        self.category_tree.see(new_category_item)

        self.on_category_tree_select()

    def show_add_client_form(self):

        ttk.Label(
            self.workspace,
            text = "Додавання нового клієнта",
            font=("Arial", 13, "bold")
        ).pack(anchor="w", pady=(5, 15))

        form = ttk.Frame(
            self.workspace
        )
        form.pack(anchor="w", fill="x")

        ttk.Label(
            form,
            text = "Назва клієнта:"
        ).grid(row=0, column=0, sticky="w", padx=5, pady=8)

        self.add_client_name_entry = ttk.Entry(
            form,
            width=33
        )
        self.add_client_name_entry.grid(row=0, column=1, sticky="w", padx=5, pady=8)

        ttk.Button(
            form,
            text = "Додати клієнта",
            command=self.save_new_client
        ).grid(row=1, column=0, sticky="w", padx=5, pady=8)

    def save_new_client(self):
        if self.conn is None or self.conn.closed:
            messagebox.showerror(
                "Помилка",
                "Немає підключення до бази даних."
            )
            return

        new_client_name = self.add_client_name_entry.get().strip()

        if not new_client_name:
            messagebox.showwarning(
                "Перевірка даних",
                "Введіть назву клієнта."
            )
            return

        name_lenght = len(new_client_name)

        if name_lenght > 200:
            messagebox.showwarning(
                    "Перевірка даних",
                    "Назва клієнта завелика"
                )
            return
        
        try:
            with self.conn.cursor() as cursor:
                cursor.execute(
                """
                SELECT EXISTS(
                    SELECT 1
                    FROM clients
                    WHERE LOWER(TRIM(name)) = LOWER(%s)
                );
                """,
                (new_client_name,)
                )

                client_exists = cursor.fetchone()[0]
        except psycopg2.Error as error:
            messagebox.showerror(
                "Помилка PostgreSQL",
                str(error)
            )
            return
        if client_exists:
            messagebox.showwarning(
                    "Перевірка даних",
                    "Такий клієнт вже існує."
                )
            return

        try:
            with self.conn.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO clients(
                        name
                    )
                    VALUES(%s)
                    RETURNING id;
                    """,
                    (new_client_name,)
                )
                new_client_id = cursor.fetchone()[0]

            self.conn.commit()

            messagebox.showinfo(
                "Успішно",
                f"Клієнта успішно додано.\nID нового клієнта: {new_client_id}"
            )

            self.add_client_name_entry.delete(0, tk.END)

            self.status.set(
                f"Додано клієнта з ID {new_client_id}"
            )

        except psycopg2.errors.UniqueViolation:
            self.conn.rollback()
            messagebox.showwarning(
                "Перевірка даних",
                "Такий клієнт вже існує."
            )
        except psycopg2.Error as error:
            self.conn.rollback()
        
            messagebox.showerror(
                "Помилка PostgreSQL",
                str(error)
            )
        

    def show_add_row_form(self):

        ttk.Label(
            self.workspace,
            text = "Додавання нового ряду",
            font=("Arial", 13, "bold")
        ).pack(anchor="w", pady=(5, 15))

        form = ttk.Frame(
            self.workspace
        )
        form.pack(anchor="w", fill="x")

        ttk.Label(
            form,
            text = "Тип ряду:",
        ).grid(row=0, column=0, sticky="w", padx=5, pady=8)

        self.row_type_var = tk.StringVar()

        self.row_type_combo = ttk.Combobox(
            form,
            textvariable= self.row_type_var,
            values = [
                "Малий ряд",
                "Великий ряд",
                "Ряд з охолодженням"
            ],
            state = "readonly",
            width=30
        )
        self.row_type_combo.grid(
            row=0, column=1, sticky="w", padx=5, pady=8
        )

        ttk.Label(
            form,
            text = "Тариф за день:"
        ).grid(row=1, column=0, sticky="w", padx=5, pady=8)

        self.row_price_entry = ttk.Entry(
            form,
            width = 33
        )
        self.row_price_entry.grid(row=1,column=1, sticky="w", padx=5, pady=8)

        ttk.Label(
            form,
            text="Введіть тариф у грошовому форматі, наприклад 25.50"
        ).grid(
            row=2, column=0, columnspan=2,
            sticky="w", padx=5, pady=3
        )

        ttk.Button(
            form,
            text="Додати ряд",
            command=self.save_new_row
        ).grid(row=3,column=0, sticky="w", padx=5, pady=8)

    def save_new_row(self):

        if self.conn is None or self.conn.closed:
            messagebox.showerror(
                "Помилка",
                "Немає підключення до бази даних."
            )
            return

        row_types = {
            "Малий ряд": "small",
            "Великий ряд": "large",
            "Ряд з охолодженням": "refrigerated"
        }

        selected_type = self.row_type_var.get()

        if selected_type not in row_types:
            messagebox.showwarning(
                "Перевірка даних",
                "Оберіть тип ряду."
            )
            return

        price_text = self.row_price_entry.get().strip()

        if not price_text:
            messagebox.showwarning(
                "Перевірка даних",
                "Введіть тариф зберігання."
            )
            return

        try:
            price = Decimal(price_text.replace(",", "."))

            if not price.is_finite() or price < 0:
                raise ValueError

            decimal_places = max(0, -price.as_tuple().exponent)

            if decimal_places > 2:
                messagebox.showwarning(
                    "Перевірка даних",
                    "Тариф повинен містити не більше двох знаків після коми."
                )
                return
            if price > Decimal("99999999.99"):
                messagebox.showwarning(
                    "Перевірка даних",
                    "Значення тарифу завелике."
                )
                return
        except (InvalidOperation, ValueError):
            messagebox.showwarning(
                "Перевірка даних",
                "Введіть коректне невід'ємне число."
            )
            return
        try:
            with self.conn.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO warehouse_rows (
                        row_type,
                        storage_price_per_day
                    )
                    VALUES(%s,%s)
                    RETURNING id;
                    """,
                    (row_types[selected_type], price)
                )

                new_row_id = cursor.fetchone()[0]

            self.conn.commit()

            messagebox.showinfo(
                "Успішно",
                f"Ряд успішно додано.\nID нового ряду: {new_row_id}"
            )

            self.row_type_var.set("")
            self.row_price_entry.delete(0, tk.END)

            self.status.set(
                f"Додано ряд з ID {new_row_id}"
            )

        except psycopg2.Error as error:
            self.conn.rollback()

            messagebox.showerror(
                "Помилка PostgreSQL",
                str(error)
            )

    def show_add_cells_to_row_form(self):

        ttk.Label(
            self.workspace,
            text = "Додавання комірок до ряду",
            font=("Arial", 13, "bold")
        ).pack(anchor="w", pady=(5, 15))
        
        form = ttk.Frame(
            self.workspace
        )
        form.pack(anchor="w", fill="x")

        if self.conn is None or self.conn.closed:
            messagebox.showerror(
                "Помилка",
                "Немає підключення до бази даних."
            )
            return

        try:
            with self.conn.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT id FROM warehouse_rows ORDER BY id;
                    """
                )

                all_row_id_list = [row[0] for row in cursor.fetchall()]

        except psycopg2.Error as error:
            messagebox.showerror(
                "Помилка PostgreSQL",
                str(error)
            )
            return

        if not all_row_id_list:
            messagebox.showinfo(
                "Інформація",
                "У базі даних поки немає жодного ряду."
            )
            return

        ttk.Label(
            form,
            text = "ID ряду:"
        ).grid(row=0, column=0, sticky="w", padx=5, pady=8)

        self.add_cell_row_id = tk.StringVar()

        self.add_cell_row_id_combo = ttk.Combobox(
            form,
            textvariable= self.add_cell_row_id,
            values=all_row_id_list,
            state = "readonly",
            width=15
        )
        self.add_cell_row_id_combo.grid(row=0, column=1, sticky="w", padx=5, pady=8)

        ttk.Label(
            form,
            text = "Тип ряду:"
        ).grid(row=1, column=1, sticky="w", padx=1, pady=8)

        self.show_row_type_in_add_cells_form_label = ttk.Label(
            form,
            text = ""
        )
        self.show_row_type_in_add_cells_form_label.grid(row=1, column=2, sticky="w", padx=3, pady=8)

        ttk.Label(
            form,
            text = "Кількість наявних комірок у цьому ряді:"
        ).grid(row=1, column=3, sticky="w", padx=5, pady=8)

        self.show_number_of_cells_in_row_in_add_cells_form_label = ttk.Label(
            form,
            text = ""
        )
        self.show_number_of_cells_in_row_in_add_cells_form_label.grid(row=1, column=4, sticky="w", padx=5, pady=8)

        ttk.Button(
            form,
            text = "Отримати дані",
            command = self.show_info_add_cells_form
        ).grid(row=1, column=0, sticky="w", padx=5, pady=8)

        ttk.Label(
            form,
            text = "Кількість нових комірок:"
        ).grid(row=2, column=0, sticky="w", padx=5, pady=8)

        self.add_cell_number_of_cells_entry = ttk.Entry(
            form,
            width = 15
        )
        self.add_cell_number_of_cells_entry.grid(row=2, column=1, sticky="w", padx=5, pady=8)

        ttk.Label(
            form,
            text = "Максимальна кількість комірок 100"
        ).grid(row=3, column=0, sticky="w", padx=5, pady=8)

        ttk.Button(
            form,
            text = "Додати комірки",
            command = self.save_new_cells
        ).grid(row=4, column=0, sticky="w", padx=5, pady=8)

    
    def save_new_cells(self):
        if self.conn is None or self.conn.closed:
            messagebox.showerror(
                "Помилка",
                "Немає підключення до бази даних."
            )
            return

        row_id = self.add_cell_row_id.get()

        if not row_id:
            messagebox.showwarning(
                "Перевірка даних",
                "Виберіть ID ряду."
            )
            return

        count_text = self.add_cell_number_of_cells_entry.get().strip()

        if not count_text:
            messagebox.showwarning(
                "Перевірка даних",
                "Введіть кількість комірок."
            )
            return

        try:
            new_cells_count = int(count_text)
        except ValueError:
            messagebox.showwarning(
                "Перевірка даних",
                "Кількість комірок повинна бути цілим числом."
            )
            return

        if new_cells_count < 1 or new_cells_count > 100:
            messagebox.showwarning(
                "Перевірка даних",
                "Кількість комірок повинна бути від 1 до 100."
            )
            return

        try:
            with self.conn.cursor() as cursor:

                cursor.execute(
                    """
                    SELECT id
                    FROM warehouse_rows
                    WHERE id = %s
                    FOR UPDATE;
                    """,
                    (row_id,)
                )

                if cursor.fetchone() is None:
                    self.conn.rollback()
                    messagebox.showwarning(
                        "Перевірка даних",
                        "Обраний ряд більше не існує."
                    )
                    return

                cursor.execute(
                    """
                    SELECT
                        COUNT(*),
                        COALESCE(MAX(cell_number), 0)
                    FROM cells
                    WHERE row_id = %s;
                    """,
                    (row_id,)
                )

                cells_count, max_cell_number = cursor.fetchone()

                if cells_count + new_cells_count > 100:
                    self.conn.rollback()
                    messagebox.showwarning(
                        "Перевірка даних",
                        "У ряді недостатньо вільних номерів комірок. "
                        "Максимальний номер — 100."
                    )
                    return

                first_cell_number = max_cell_number + 1

                cursor.executemany(
                    """
                    INSERT INTO cells (
                        row_id,
                        cell_number
                    )
                    VALUES (%s, %s);
                    """,
                    [
                        (row_id, first_cell_number + i)
                        for i in range(new_cells_count)
                    ]
                )

            self.conn.commit()

        except psycopg2.Error as error:
            self.conn.rollback()
            messagebox.showerror(
                "Помилка PostgreSQL",
                str(error)
            )
            return

        messagebox.showinfo(
            "Успішно",
            f"Успішно додано {new_cells_count} комірок "
            f"до ряду з ID {row_id}."
        )

        self.status.set(
            f"Додано {new_cells_count} комірок до ряду з ID {row_id}"
        )

        self.add_cell_number_of_cells_entry.delete(0, tk.END)

        self.show_info_add_cells_form()


    def show_info_add_cells_form(self):

        if self.conn is None or self.conn.closed:
            messagebox.showerror(
                "Помилка",
                "Немає підключення до бази даних."
            )
            return

        row_id = self.add_cell_row_id.get()

        if not row_id:
            messagebox.showerror(
                "Помилка",
                "Виберіть ID ряду"
            )
            return
        
        try:
            with self.conn.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT row_type FROM warehouse_rows
                    WHERE id = %s;
                    """,
                    (row_id,)
                )
                row_type = cursor.fetchone()[0]
        except psycopg2.Error as error:
            messagebox.showerror(
                "Помилка PostgreSQL",
                str(error)
            )
        try:
            with self.conn.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT COUNT(*) FROM cells WHERE row_id = %s;
                    """,
                    (row_id,)
                )
                cells_count = cursor.fetchone()[0]
        except psycopg2.Error as error:
            messagebox.showerror(
                "Помилка PostgreSQL",
                str(error)
            )

        row_types = {
            "small": "Ряд для малих товарів",
            "large": "Ряд для великих товарів",
            "refrigerated": "Ряд з охолодженням"
        }

        self.show_row_type_in_add_cells_form_label.config(text=row_types[row_type])
        self.show_number_of_cells_in_row_in_add_cells_form_label.config(text=cells_count)

    def clear_workspace(self):
        for widget in self.workspace.winfo_children():
            widget.destroy()

if __name__ == "__main__":
    root = tk.Tk()
    app = WarehouseDataControllAPP(root)
    root.mainloop()