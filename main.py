import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
import sqlite3
from datetime import datetime

DB_NAME = "store_database.db"


def get_connection():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """Создает таблицы, если их нет, и добавляет колонку скидки при необходимости."""
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            category TEXT NOT NULL,
            price REAL NOT NULL,
            quantity INTEGER NOT NULL DEFAULT 0
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS receipts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT NOT NULL,
            total_amount REAL NOT NULL
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS receipt_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            receipt_id INTEGER,
            product_id INTEGER,
            quantity INTEGER,
            price_at_sale REAL,
            discount_percent REAL DEFAULT 0.0,
            FOREIGN KEY(receipt_id) REFERENCES receipts(id)
        )
    ''')

    # Миграция: добавляем поле скидки, если его нет
    try:
        cursor.execute("ALTER TABLE receipt_items ADD COLUMN discount_percent REAL DEFAULT 0.0")
    except sqlite3.OperationalError:
        pass

    conn.commit()
    conn.close()


def add_sample_data():
    """Заполняет базу тестовыми данными, если она пустая."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM products")
    if cursor.fetchone()[0] > 0:
        conn.close()
        return

    print("Загрузка тестовых данных...")
    products_data = [
        ('Смартфон iPhone 15', 'Электроника', 79990.00, 15),
        ('Молоко 3.2% 1л', 'Продукты', 89.00, 100),
        ('Хлеб бородинский', 'Продукты', 45.00, 50),
        ('Яблоки Гала 1кг', 'Продукты', 120.00, 80),
        ('Футболка белая M', 'Одежда', 890.00, 35),
        ('Чайник электрический', 'Бытовая техника', 2490.00, 18),
    ]
    cursor.executemany('INSERT INTO products (name, category, price, quantity) VALUES (?, ?, ?, ?)', products_data)

    receipts_data = [
        ('2024-01-15', 313.00),
        ('2024-01-14', 160.20),
        ('2024-01-13', 2670.00),
    ]
    cursor.executemany('INSERT INTO receipts (date, total_amount) VALUES (?, ?)', receipts_data)

    receipt_items_data = [
        (1, 2, 2, 89.00, 0.0), (1, 3, 3, 45.00, 0.0),
        (2, 2, 2, 89.00, 10.0),
        (3, 5, 3, 890.00, 0.0),
    ]
    cursor.executemany(
        'INSERT INTO receipt_items (receipt_id, product_id, quantity, price_at_sale, discount_percent) VALUES (?, ?, ?, ?, ?)',
        receipt_items_data
    )

    conn.commit()
    conn.close()
    print("Тестовые данные добавлены!")


class StoreApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Магазин: Склад, Касса, Отчёты")
        self.geometry("950x650")
        self.cart = []

        # Инициализируем БД один раз при старте
        init_db()

        tab_control = ttk.Notebook(self)
        tab_inventory = ttk.Frame(tab_control)
        tab_sales = ttk.Frame(tab_control)
        tab_reports = ttk.Frame(tab_control)

        tab_control.add(tab_inventory, text=' Склад')
        tab_control.add(tab_sales, text=' Касса')
        tab_control.add(tab_reports, text=' Отчёты')
        tab_control.pack(expand=1, fill="both")

        self.setup_inventory_tab(tab_inventory)
        self.setup_sales_tab(tab_sales)
        self.setup_reports_tab(tab_reports)

    # СКЛАД
    def setup_inventory_tab(self, parent):
        frame_input = ttk.LabelFrame(parent, text="Добавить новый товар")
        frame_input.pack(fill="x", padx=10, pady=10)

        ttk.Label(frame_input, text="Название:").grid(row=0, column=0, padx=5, pady=5)
        self.ent_name = ttk.Entry(frame_input, width=20)
        self.ent_name.grid(row=0, column=1)

        ttk.Label(frame_input, text="Категория:").grid(row=0, column=2, padx=5, pady=5)
        self.ent_cat = ttk.Entry(frame_input, width=15)
        self.ent_cat.grid(row=0, column=3)

        ttk.Label(frame_input, text="Цена:").grid(row=0, column=4, padx=5, pady=5)
        self.ent_price = ttk.Entry(frame_input, width=10)
        self.ent_price.grid(row=0, column=5)

        ttk.Label(frame_input, text="Кол-во:").grid(row=0, column=6, padx=5, pady=5)
        self.ent_qty = ttk.Entry(frame_input, width=10)
        self.ent_qty.grid(row=0, column=7)

        ttk.Button(frame_input, text="Добавить", command=self.add_product).grid(row=0, column=8, padx=10)

        cols = ("ID", "Название", "Категория", "Цена", "Остаток")
        self.tree_products = ttk.Treeview(parent, columns=cols, show="headings")
        for col in cols:
            self.tree_products.heading(col, text=col)
            self.tree_products.column(col, width=100 if col != "Название" else 250)
        self.tree_products.pack(fill="both", expand=True, padx=10, pady=5)

        # Контекстное меню по ПКМ
        self.context_menu = tk.Menu(self, tearoff=0)
        self.context_menu.add_command(label="Пополнить склад", command=self.replenish_product)
        self.context_menu.add_command(label="Удалить товар", command=self.delete_product)
        self.tree_products.bind("<Button-3>", self.show_context_menu)

        self.refresh_products()

    def show_context_menu(self, event):
        item = self.tree_products.identify_row(event.y)
        if item:
            self.tree_products.selection_set(item)
            self.context_menu.post(event.x_root, event.y_root)

    def add_product(self):
        try:
            name = self.ent_name.get().strip()
            cat = self.ent_cat.get().strip()
            price = float(self.ent_price.get())
            qty = int(self.ent_qty.get())

            if not name:
                return messagebox.showerror("Ошибка", "Введите название товара")

            conn = get_connection()
            cursor = conn.execute("SELECT id, quantity FROM products WHERE name = ?", (name,))
            existing = cursor.fetchone()

            if existing:
                msg = f"Товар '{name}' уже есть на складе (остаток: {existing['quantity']}).\nПополнить его на {qty} шт. и обновить цену?"
                if messagebox.askyesno("Дубликат", msg):
                    conn.execute("UPDATE products SET quantity = quantity + ?, price = ?, category = ? WHERE id = ?",
                                 (qty, price, cat, existing['id']))
                    messagebox.showinfo("Успех", "Остаток пополнен, цена обновлена")
                else:
                    conn.close()
                    return
            else:
                conn.execute("INSERT INTO products (name, category, price, quantity) VALUES (?, ?, ?, ?)",
                             (name, cat, price, qty))
                messagebox.showinfo("Успех", "Новый товар добавлен")

            conn.commit()
            conn.close()

            self.ent_name.delete(0, tk.END)
            self.ent_cat.delete(0, tk.END)
            self.ent_price.delete(0, tk.END)
            self.ent_qty.delete(0, tk.END)
            self.refresh_products()

        except ValueError:
            messagebox.showerror("Ошибка", "Неверный формат цены или количества")

    def delete_product(self):
        selection = self.tree_products.selection()
        if not selection:
            return messagebox.showwarning("Внимание", "Выберите товар (кликните правой кнопкой мыши)")

        item = self.tree_products.item(selection[0])
        prod_name = item['values'][1]

        if messagebox.askyesno("Подтверждение", f"Вы уверены, что хотите удалить '{prod_name}'?"):
            prod_id = item['values'][0]
            conn = get_connection()
            conn.execute("DELETE FROM products WHERE id = ?", (prod_id,))
            conn.commit()
            conn.close()
            self.refresh_products()
            messagebox.showinfo("Успех", "Товар удален")

    def replenish_product(self):
        selection = self.tree_products.selection()
        if not selection:
            return messagebox.showwarning("Внимание", "Выберите товар")

        item = self.tree_products.item(selection[0])
        prod_id = item['values'][0]
        prod_name = item['values'][1]
        current_qty = item['values'][4]

        amount = simpledialog.askinteger("Пополнение",
                                         f"Сколько единиц добавить?\nТовар: {prod_name}\nСейчас: {current_qty}",
                                         minvalue=1)

        if amount:
            conn = get_connection()
            conn.execute("UPDATE products SET quantity = quantity + ? WHERE id = ?", (amount, prod_id))
            conn.commit()
            conn.close()
            self.refresh_products()
            messagebox.showinfo("Успех", f"Добавлено {amount} шт. к товару '{prod_name}'")

    def refresh_products(self):
        for item in self.tree_products.get_children():
            self.tree_products.delete(item)

        conn = get_connection()
        rows = conn.execute("SELECT id, name, category, price, quantity FROM products").fetchall()
        for row in rows:
            self.tree_products.insert("", tk.END, values=(
                row["id"], row["name"], row["category"], row["price"], row["quantity"]
            ))
        conn.close()

    #КАССА
    def setup_sales_tab(self, parent):
        frame_ctrl = ttk.Frame(parent)
        frame_ctrl.pack(fill="x", padx=10, pady=10)

        ttk.Label(frame_ctrl, text="Категория:").pack(side=tk.LEFT, padx=5)
        self.combo_category_filter = ttk.Combobox(frame_ctrl, state="readonly", width=20)
        self.combo_category_filter.pack(side=tk.LEFT, padx=5)
        self.combo_category_filter.bind("<<ComboboxSelected>>", lambda e: self.update_product_combo())

        ttk.Button(frame_ctrl, text="Категории", command=self.update_category_filter).pack(side=tk.LEFT, padx=5)

        ttk.Label(frame_ctrl, text="Товар:").pack(side=tk.LEFT, padx=5)
        self.combo_product = ttk.Combobox(frame_ctrl, state="readonly", width=35)
        self.combo_product.pack(side=tk.LEFT, padx=5)

        ttk.Label(frame_ctrl, text="Кол-во:").pack(side=tk.LEFT, padx=5)
        self.ent_sale_qty = ttk.Entry(frame_ctrl, width=5)
        self.ent_sale_qty.insert(0, "1")
        self.ent_sale_qty.pack(side=tk.LEFT, padx=5)

        ttk.Label(frame_ctrl, text="Скидка (%):").pack(side=tk.LEFT, padx=5)
        self.ent_discount = ttk.Entry(frame_ctrl, width=5)
        self.ent_discount.insert(0, "0")
        self.ent_discount.pack(side=tk.LEFT, padx=5)

        ttk.Button(frame_ctrl, text="В корзину", command=self.add_to_cart).pack(side=tk.LEFT, padx=10)

        cols_cart = ("Товар", "Цена", "Кол-во", "Скидка %", "Итого")
        self.tree_cart = ttk.Treeview(parent, columns=cols_cart, show="headings")
        for col in cols_cart:
            self.tree_cart.heading(col, text=col)
            self.tree_cart.column(col, width=150)
        self.tree_cart.pack(fill="both", expand=True, padx=10, pady=5)

        frame_total = ttk.Frame(parent)
        frame_total.pack(fill="x", padx=10, pady=10)
        self.lbl_total = ttk.Label(frame_total, text="Итого: 0.00 руб.", font=("Arial", 14, "bold"))
        self.lbl_total.pack(side=tk.RIGHT, padx=10)
        ttk.Button(frame_total, text="Оформить чек", command=self.checkout).pack(side=tk.LEFT, padx=10)

        self.update_category_filter()

    def update_category_filter(self):
        conn = get_connection()
        categories = conn.execute("SELECT DISTINCT category FROM products ORDER BY category").fetchall()
        category_list = ["Все категории"] + [cat["category"] for cat in categories]
        self.combo_category_filter['values'] = category_list
        self.combo_category_filter.set("Все категории")
        conn.close()
        self.update_product_combo()

    def update_product_combo(self):
        conn = get_connection()
        selected_category = self.combo_category_filter.get()

        if selected_category == "Все категории" or not selected_category:
            rows = conn.execute(
                "SELECT id, name, price, quantity FROM products WHERE quantity > 0 ORDER BY category, name").fetchall()
        else:
            rows = conn.execute(
                "SELECT id, name, price, quantity FROM products WHERE quantity > 0 AND category = ? ORDER BY name",
                (selected_category,)
            ).fetchall()

        self.combo_product['values'] = [f"{r['id']} | {r['name']} (Ост: {r['quantity']}) - {r['price']}р" for r in rows]

        if rows:
            self.combo_product.set(
                f'{rows[0]["id"]} | {rows[0]["name"]} (Ост: {rows[0]["quantity"]}) - {rows[0]["price"]}р')
        else:
            self.combo_product.set('')
        conn.close()

    def add_to_cart(self):
        val = self.combo_product.get()
        if not val:
            return messagebox.showwarning("Внимание", "Выберите товар")

        # Парсим данные
        pid = int(val.split(" | ")[0])
        price = float(val.split(" - ")[1].replace("р", ""))
        stock = int(val.split("(Ост: ")[1].split(")")[0])
        name = val.split(" | ")[1].split(" (")[0]

        try:
            qty = int(self.ent_sale_qty.get())
            discount = float(self.ent_discount.get())
        except ValueError:
            return messagebox.showerror("Ошибка", "Неверный формат данных")

        if qty <= 0: return messagebox.showerror("Ошибка", "Количество должно быть > 0")
        if not (0 <= discount <= 100): return messagebox.showerror("Ошибка", "Скидка должна быть от 0 до 100%")
        if qty > stock: return messagebox.showerror("Ошибка", f"Недостаточно товара! Доступно: {stock}")

        # Если товар уже в корзине, суммируем количество
        for i, item in enumerate(self.cart):
            if item[0] == pid:
                new_qty = item[3] + qty
                if new_qty > stock: return messagebox.showerror("Ошибка", f"Превышен остаток на складе ({stock})")
                self.cart[i] = (pid, name, price, new_qty, discount)
                self.render_cart()
                return

        self.cart.append((pid, name, price, qty, discount))
        self.render_cart()

    def render_cart(self):
        for item in self.tree_cart.get_children():
            self.tree_cart.delete(item)
        total = 0
        for pid, name, price, qty, discount in self.cart:
            line_total = price * qty * (1 - discount / 100)
            total += line_total
            self.tree_cart.insert("", tk.END,
                                  values=(name, f"{price:.2f}", qty, f"{discount:.1f}%", f"{line_total:.2f}"))
        self.lbl_total.config(text=f"Итого: {total:.2f} руб.")

    def checkout(self):
        if not self.cart:
            return messagebox.showwarning("Внимание", "Корзина пуста")

        conn = get_connection()
        cursor = conn.cursor()
        total = sum(item[2] * item[3] * (1 - item[4] / 100) for item in self.cart)
        date_now = datetime.now().strftime("%Y-%m-%d")

        try:
            cursor.execute("INSERT INTO receipts (date, total_amount) VALUES (?, ?)", (date_now, total))
            receipt_id = cursor.lastrowid

            for pid, name, price, qty, discount in self.cart:
                cursor.execute(
                    "INSERT INTO receipt_items (receipt_id, product_id, quantity, price_at_sale, discount_percent) VALUES (?, ?, ?, ?, ?)",
                    (receipt_id, pid, qty, price, discount)
                )
                cursor.execute("UPDATE products SET quantity = quantity - ? WHERE id = ?", (qty, pid))

            conn.commit()
            messagebox.showinfo("Успех", f"Чек №{receipt_id} оформлен. Итого: {total:.2f} руб.")
            self.cart = []
            self.render_cart()
            self.update_product_combo()
            self.refresh_products()
        except Exception as e:
            conn.rollback()
            messagebox.showerror("Ошибка БД", str(e))
        finally:
            conn.close()

    #ОТЧЕТЫ
    def setup_reports_tab(self, parent):
        frame_date = ttk.Frame(parent)
        frame_date.pack(fill="x", padx=10, pady=10)

        ttk.Label(frame_date, text="Дата отчета:").pack(side=tk.LEFT)
        self.combo_report_date = ttk.Combobox(frame_date, state="readonly", width=15)
        self.combo_report_date.pack(side=tk.LEFT, padx=5)
        ttk.Button(frame_date, text="Обновить даты", command=self.update_report_dates).pack(side=tk.LEFT, padx=5)
        ttk.Button(frame_date, text="Сформировать", command=self.generate_report).pack(side=tk.LEFT, padx=5)

        cols_rep = ("Товар", "Продано (шт)", "Сумма (со скидками)")
        self.tree_report = ttk.Treeview(parent, columns=cols_rep, show="headings")
        for col in cols_rep:
            self.tree_report.heading(col, text=col)
            self.tree_report.column(col, width=200)
        self.tree_report.pack(fill="both", expand=True, padx=10, pady=5)

        self.lbl_revenue = ttk.Label(parent, text="Выручка за день: 0.00 руб.", font=("Arial", 12, "bold"))
        self.lbl_revenue.pack(pady=10)
        self.update_report_dates()

    def update_report_dates(self):
        conn = get_connection()
        try:
            rows = conn.execute("SELECT DISTINCT date FROM receipts ORDER BY date DESC").fetchall()
            dates = [r["date"] for r in rows]
            if dates:
                self.combo_report_date['values'] = dates
                self.combo_report_date.set(dates[0])
            else:
                self.combo_report_date['values'] = ["Нет продаж"]
                self.combo_report_date.set("Нет продаж")
        finally:
            conn.close()

    def generate_report(self):
        date_filter = self.combo_report_date.get()
        if not date_filter or date_filter == "Нет продаж":
            return messagebox.showerror("Ошибка", "Нет данных для отчета")

        for item in self.tree_report.get_children():
            self.tree_report.delete(item)

        conn = get_connection()
        query_items = """
            SELECT p.name, SUM(ri.quantity) as total_sold, 
                   SUM(ri.quantity * ri.price_at_sale * (1 - ri.discount_percent/100)) as sum_sold
            FROM receipt_items ri
            JOIN products p ON ri.product_id = p.id
            JOIN receipts r ON ri.receipt_id = r.id
            WHERE r.date = ?
            GROUP BY p.id, p.name
        """
        for row in conn.execute(query_items, (date_filter,)).fetchall():
            self.tree_report.insert("", tk.END, values=(row["name"], row["total_sold"], f"{row['sum_sold']:.2f}"))

        rev = conn.execute("SELECT COALESCE(SUM(total_amount), 0) FROM receipts WHERE date = ?", (date_filter,)).fetchone()[0]
        self.lbl_revenue.config(text=f"Выручка за {date_filter}: {rev:.2f} руб.")
        conn.close()


if __name__ == "__main__":
    init_db()
    add_sample_data()
    app = StoreApp()
    app.mainloop()