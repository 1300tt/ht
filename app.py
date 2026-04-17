from __future__ import annotations

import os
import sqlite3
from dataclasses import dataclass
from datetime import datetime
from functools import wraps
from pathlib import Path
from typing import Any

from flask import (
    Flask,
    flash,
    g,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "store.db"

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "dev-secret-change-me")


@dataclass
class CartItem:
    product_id: int
    name: str
    price: float
    quantity: int
    image_url: str

    @property
    def subtotal(self) -> float:
        return self.price * self.quantity


def get_db() -> sqlite3.Connection:
    if "db" not in g:
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        g.db = conn
    return g.db


@app.teardown_appcontext
def close_db(_: Any) -> None:
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db() -> None:
    db = sqlite3.connect(DB_PATH)
    cur = db.cursor()

    cur.executescript(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            full_name TEXT NOT NULL,
            is_admin INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            description TEXT NOT NULL,
            price REAL NOT NULL,
            stock INTEGER NOT NULL,
            image_url TEXT,
            is_active INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            order_no TEXT UNIQUE NOT NULL,
            total_amount REAL NOT NULL,
            status TEXT NOT NULL,
            shipping_name TEXT NOT NULL,
            shipping_phone TEXT NOT NULL,
            shipping_address TEXT NOT NULL,
            note TEXT,
            created_at TEXT NOT NULL,
            FOREIGN KEY(user_id) REFERENCES users(id)
        );

        CREATE TABLE IF NOT EXISTS order_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id INTEGER NOT NULL,
            product_id INTEGER NOT NULL,
            product_name TEXT NOT NULL,
            unit_price REAL NOT NULL,
            quantity INTEGER NOT NULL,
            subtotal REAL NOT NULL,
            FOREIGN KEY(order_id) REFERENCES orders(id),
            FOREIGN KEY(product_id) REFERENCES products(id)
        );
        """
    )

    cur.execute("SELECT COUNT(*) AS c FROM users WHERE is_admin = 1")
    if cur.fetchone()["c"] == 0:
        cur.execute(
            """
            INSERT INTO users(email, password_hash, full_name, is_admin, created_at)
            VALUES (?, ?, ?, 1, ?)
            """,
            (
                "admin@example.com",
                generate_password_hash("admin123"),
                "Platform Admin",
                datetime.utcnow().isoformat(),
            ),
        )

    cur.execute("SELECT COUNT(*) AS c FROM products")
    if cur.fetchone()["c"] == 0:
        now = datetime.utcnow().isoformat()
        products = [
            (
                "轻奢机械键盘",
                "全键热插拔 + Gasket 结构，适合办公与游戏。",
                699.0,
                120,
                "https://images.unsplash.com/photo-1511467687858-23d96c32e4ae",
                now,
            ),
            (
                "降噪蓝牙耳机",
                "40dB 主动降噪，支持双设备连接与快充。",
                899.0,
                85,
                "https://images.unsplash.com/photo-1505740420928-5e560c06d30e",
                now,
            ),
            (
                "4K 智能显示器",
                "27 英寸 4K IPS，Type-C 一线连接。",
                2199.0,
                30,
                "https://images.unsplash.com/photo-1527443224154-c4f061c1281d",
                now,
            ),
            (
                "桌面氛围灯",
                "多场景动态光效，支持 App 调光。",
                299.0,
                250,
                "https://images.unsplash.com/photo-1524484485831-a92ffc0de03f",
                now,
            ),
        ]
        cur.executemany(
            """
            INSERT INTO products(name, description, price, stock, image_url, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            products,
        )

    db.commit()
    db.close()


def login_required(view):
    @wraps(view)
    def wrapped_view(**kwargs):
        if not session.get("user_id"):
            flash("请先登录。", "warning")
            return redirect(url_for("login"))
        return view(**kwargs)

    return wrapped_view


def admin_required(view):
    @wraps(view)
    def wrapped_view(**kwargs):
        user = current_user()
        if not user or not user["is_admin"]:
            flash("需要管理员权限。", "danger")
            return redirect(url_for("index"))
        return view(**kwargs)

    return wrapped_view


def current_user() -> sqlite3.Row | None:
    user_id = session.get("user_id")
    if not user_id:
        return None
    db = get_db()
    return db.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()


def get_cart() -> dict[str, int]:
    return session.setdefault("cart", {})


def cart_items() -> list[CartItem]:
    db = get_db()
    items: list[CartItem] = []
    for pid, qty in get_cart().items():
        product = db.execute(
            "SELECT id, name, price, image_url, is_active FROM products WHERE id = ?",
            (int(pid),),
        ).fetchone()
        if not product or not product["is_active"]:
            continue
        items.append(
            CartItem(
                product_id=product["id"],
                name=product["name"],
                price=product["price"],
                quantity=int(qty),
                image_url=product["image_url"] or "",
            )
        )
    return items


def cart_total(items: list[CartItem]) -> float:
    return sum(item.subtotal for item in items)


@app.context_processor
def inject_globals() -> dict[str, Any]:
    items = cart_items()
    return {
        "current_user": current_user(),
        "cart_count": sum(item.quantity for item in items),
    }


@app.route("/")
def index():
    db = get_db()
    q = request.args.get("q", "").strip()
    if q:
        products = db.execute(
            """
            SELECT * FROM products
            WHERE is_active = 1 AND (name LIKE ? OR description LIKE ?)
            ORDER BY created_at DESC
            """,
            (f"%{q}%", f"%{q}%"),
        ).fetchall()
    else:
        products = db.execute(
            "SELECT * FROM products WHERE is_active = 1 ORDER BY created_at DESC"
        ).fetchall()
    return render_template("index.html", products=products, query=q)


@app.route("/product/<int:product_id>")
def product_detail(product_id: int):
    db = get_db()
    product = db.execute(
        "SELECT * FROM products WHERE id = ? AND is_active = 1", (product_id,)
    ).fetchone()
    if not product:
        flash("商品不存在。", "danger")
        return redirect(url_for("index"))
    return render_template("product_detail.html", product=product)


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        full_name = request.form["full_name"].strip()
        email = request.form["email"].strip().lower()
        password = request.form["password"].strip()

        if not full_name or not email or len(password) < 6:
            flash("请填写完整信息，密码至少 6 位。", "danger")
            return render_template("register.html")

        db = get_db()
        try:
            db.execute(
                """
                INSERT INTO users(email, password_hash, full_name, created_at)
                VALUES (?, ?, ?, ?)
                """,
                (email, generate_password_hash(password), full_name, datetime.utcnow().isoformat()),
            )
            db.commit()
        except sqlite3.IntegrityError:
            flash("该邮箱已注册。", "warning")
            return render_template("register.html")

        flash("注册成功，请登录。", "success")
        return redirect(url_for("login"))

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form["email"].strip().lower()
        password = request.form["password"].strip()

        db = get_db()
        user = db.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()

        if not user or not check_password_hash(user["password_hash"], password):
            flash("邮箱或密码错误。", "danger")
            return render_template("login.html")

        session["user_id"] = user["id"]
        flash("登录成功。", "success")
        return redirect(url_for("index"))

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("您已退出登录。", "info")
    return redirect(url_for("index"))


@app.route("/cart")
def cart_view():
    items = cart_items()
    return render_template("cart.html", items=items, total=cart_total(items))


@app.route("/cart/add/<int:product_id>", methods=["POST"])
def cart_add(product_id: int):
    db = get_db()
    product = db.execute(
        "SELECT id, stock, is_active FROM products WHERE id = ?", (product_id,)
    ).fetchone()
    if not product or not product["is_active"]:
        flash("商品不存在。", "danger")
        return redirect(url_for("index"))

    cart = get_cart()
    key = str(product_id)
    current_qty = int(cart.get(key, 0))
    if current_qty >= product["stock"]:
        flash("库存不足。", "warning")
    else:
        cart[key] = current_qty + 1
        session.modified = True
        flash("已加入购物车。", "success")
    return redirect(request.referrer or url_for("index"))


@app.route("/cart/update", methods=["POST"])
def cart_update():
    cart = get_cart()
    for key in list(cart.keys()):
        qty_raw = request.form.get(f"qty_{key}", "0")
        try:
            qty = int(qty_raw)
        except ValueError:
            qty = 0

        if qty <= 0:
            cart.pop(key, None)
        else:
            cart[key] = qty
    session.modified = True
    flash("购物车已更新。", "success")
    return redirect(url_for("cart_view"))


@app.route("/checkout", methods=["GET", "POST"])
@login_required
def checkout():
    items = cart_items()
    if not items:
        flash("购物车为空。", "warning")
        return redirect(url_for("index"))

    if request.method == "POST":
        shipping_name = request.form["shipping_name"].strip()
        shipping_phone = request.form["shipping_phone"].strip()
        shipping_address = request.form["shipping_address"].strip()
        note = request.form.get("note", "").strip()

        if not shipping_name or not shipping_phone or not shipping_address:
            flash("请填写完整收货信息。", "danger")
            return render_template("checkout.html", items=items, total=cart_total(items))

        db = get_db()
        # 重新校验库存
        for item in items:
            product = db.execute(
                "SELECT stock, is_active FROM products WHERE id = ?", (item.product_id,)
            ).fetchone()
            if not product or not product["is_active"] or product["stock"] < item.quantity:
                flash(f"商品 {item.name} 库存不足，请调整购物车。", "danger")
                return redirect(url_for("cart_view"))

        total = cart_total(items)
        order_no = f"ORD{datetime.utcnow().strftime('%Y%m%d%H%M%S%f')}"
        now = datetime.utcnow().isoformat()

        cur = db.cursor()
        cur.execute(
            """
            INSERT INTO orders(
                user_id, order_no, total_amount, status,
                shipping_name, shipping_phone, shipping_address, note, created_at
            ) VALUES (?, ?, ?, 'PAID', ?, ?, ?, ?, ?)
            """,
            (
                session["user_id"],
                order_no,
                total,
                shipping_name,
                shipping_phone,
                shipping_address,
                note,
                now,
            ),
        )
        order_id = cur.lastrowid

        for item in items:
            cur.execute(
                """
                INSERT INTO order_items(
                    order_id, product_id, product_name, unit_price, quantity, subtotal
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    order_id,
                    item.product_id,
                    item.name,
                    item.price,
                    item.quantity,
                    item.subtotal,
                ),
            )
            cur.execute(
                "UPDATE products SET stock = stock - ? WHERE id = ?",
                (item.quantity, item.product_id),
            )

        db.commit()
        session["cart"] = {}
        flash(f"下单成功！订单号：{order_no}", "success")
        return redirect(url_for("my_orders"))

    return render_template("checkout.html", items=items, total=cart_total(items))


@app.route("/orders")
@login_required
def my_orders():
    db = get_db()
    orders = db.execute(
        """
        SELECT * FROM orders
        WHERE user_id = ?
        ORDER BY created_at DESC
        """,
        (session["user_id"],),
    ).fetchall()
    return render_template("orders.html", orders=orders)


@app.route("/admin")
@admin_required
def admin_dashboard():
    db = get_db()
    stats = {
        "users": db.execute("SELECT COUNT(*) AS c FROM users").fetchone()["c"],
        "products": db.execute("SELECT COUNT(*) AS c FROM products").fetchone()["c"],
        "orders": db.execute("SELECT COUNT(*) AS c FROM orders").fetchone()["c"],
        "revenue": db.execute(
            "SELECT COALESCE(SUM(total_amount), 0) AS s FROM orders WHERE status = 'PAID'"
        ).fetchone()["s"],
    }
    products = db.execute("SELECT * FROM products ORDER BY created_at DESC").fetchall()
    return render_template("admin_dashboard.html", stats=stats, products=products)


@app.route("/admin/product/create", methods=["POST"])
@admin_required
def admin_product_create():
    name = request.form["name"].strip()
    description = request.form["description"].strip()
    price = request.form.get("price", "0").strip()
    stock = request.form.get("stock", "0").strip()
    image_url = request.form.get("image_url", "").strip()

    try:
        price_v = float(price)
        stock_v = int(stock)
    except ValueError:
        flash("价格或库存格式错误。", "danger")
        return redirect(url_for("admin_dashboard"))

    if not name or not description or price_v <= 0 or stock_v < 0:
        flash("请填写正确的商品信息。", "warning")
        return redirect(url_for("admin_dashboard"))

    db = get_db()
    db.execute(
        """
        INSERT INTO products(name, description, price, stock, image_url, created_at)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (name, description, price_v, stock_v, image_url, datetime.utcnow().isoformat()),
    )
    db.commit()
    flash("商品已创建。", "success")
    return redirect(url_for("admin_dashboard"))


@app.route("/admin/product/toggle/<int:product_id>", methods=["POST"])
@admin_required
def admin_product_toggle(product_id: int):
    db = get_db()
    db.execute(
        "UPDATE products SET is_active = CASE WHEN is_active = 1 THEN 0 ELSE 1 END WHERE id = ?",
        (product_id,),
    )
    db.commit()
    flash("商品状态已切换。", "info")
    return redirect(url_for("admin_dashboard"))


if __name__ == "__main__":
    init_db()
    app.run(debug=True)
