"""Stockwise: aplikasi inventaris dengan REST API, Flask, dan SQLite."""

import csv
import io
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from flask import Flask, Response, jsonify, render_template, request

from models import InventoryProduct, StockMovement

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_DATABASE = BASE_DIR / "data" / "inventory.db"

SEED_PRODUCTS = [
    ("SKU-1001", "Kopi Arabika 250 g", "Bahan Baku", "Nusantara Roastery", "pack", 24, 8, 65000),
    ("SKU-1002", "Teh Earl Grey", "Bahan Baku", "Tea House Jakarta", "box", 7, 10, 42000),
    ("SKU-1003", "Botol Kaca 500 ml", "Kemasan", "Prima Packaging", "pcs", 86, 20, 12500),
    ("SKU-1004", "Gula Aren 1 kg", "Bahan Baku", "Kebun Rasa", "pack", 4, 8, 38000),
    ("SKU-1005", "Paper Cup 12 oz", "Kemasan", "Prima Packaging", "pack", 155, 40, 1500),
    ("SKU-1006", "Cokelat Dark 70%", "Bahan Baku", "Cacao Nusantara", "bar", 12, 12, 56000),
    ("SKU-1007", "Sirup Vanilla", "Perisa", "Aroma Kita", "botol", 19, 6, 47500),
    ("SKU-1008", "Label Produk 5 x 8 cm", "Kemasan", "Cetak Cepat", "roll", 32, 10, 22000),
]


@contextmanager
def database_connection(database_path):
    """Buka koneksi SQLite dan pastikan commit/rollback serta close dilakukan."""
    path = Path(database_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(str(path))
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def init_database(database_path):
    with database_connection(database_path) as connection:
        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS products (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                sku TEXT NOT NULL UNIQUE,
                name TEXT NOT NULL,
                category TEXT NOT NULL,
                supplier TEXT NOT NULL DEFAULT '',
                unit TEXT NOT NULL DEFAULT 'pcs',
                stock INTEGER NOT NULL DEFAULT 0 CHECK (stock >= 0),
                min_stock INTEGER NOT NULL DEFAULT 5 CHECK (min_stock >= 0),
                price REAL NOT NULL DEFAULT 0 CHECK (price >= 0),
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS stock_movements (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                product_id INTEGER,
                product_name TEXT NOT NULL,
                sku TEXT NOT NULL,
                change_amount INTEGER NOT NULL,
                reason TEXT NOT NULL,
                note TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE SET NULL
            );
            """
        )
        count = connection.execute("SELECT COUNT(*) FROM products").fetchone()[0]
        if count == 0:
            for product in SEED_PRODUCTS:
                sku, name, category, supplier, unit, stock, min_stock, price = product
                cursor = connection.execute(
                    """INSERT INTO products
                       (sku, name, category, supplier, unit, stock, min_stock, price)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                    product,
                )
                if stock > 0:
                    connection.execute(
                        """INSERT INTO stock_movements
                           (product_id, product_name, sku, change_amount, reason, note)
                           VALUES (?, ?, ?, ?, ?, ?)""",
                        (cursor.lastrowid, name, sku, stock, "Stok awal", "Data contoh aplikasi"),
                    )


def row_to_dict(row):
    return dict(row) if row is not None else None


def product_to_dict(row):
    return InventoryProduct.from_row(row).to_dict() if row is not None else None


def movement_to_dict(row):
    return StockMovement.from_row(row).to_dict() if row is not None else None


def validate_text(payload, field, label, required=True, default=""):
    value = payload.get(field, default)
    if value is None:
        value = ""
    if not isinstance(value, str):
        raise ValueError(f"{label} harus berupa teks.")
    value = value.strip()
    if required and not value:
        raise ValueError(f"{label} wajib diisi.")
    return value


def validate_nonnegative_int(value, label):
    if isinstance(value, bool):
        raise ValueError(f"{label} harus berupa bilangan bulat 0 atau lebih.")
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        raise ValueError(f"{label} harus berupa bilangan bulat 0 atau lebih.")
    if parsed < 0 or str(value).strip() not in (str(parsed), f"{parsed}.0"):
        raise ValueError(f"{label} harus berupa bilangan bulat 0 atau lebih.")
    return parsed


def validate_positive_int(value, label):
    parsed = validate_nonnegative_int(value, label)
    if parsed < 1:
        raise ValueError(f"{label} harus lebih besar dari 0.")
    return parsed


def validate_price(value):
    if isinstance(value, bool):
        raise ValueError("Harga harus berupa angka 0 atau lebih.")
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        raise ValueError("Harga harus berupa angka 0 atau lebih.")
    if parsed < 0 or parsed != parsed or parsed == float("inf"):
        raise ValueError("Harga harus berupa angka 0 atau lebih.")
    return parsed


def validate_product_payload(payload, include_stock):
    if not isinstance(payload, dict):
        raise ValueError("Body harus berupa objek JSON.")

    sku = validate_text(payload, "sku", "SKU").upper()
    name = validate_text(payload, "name", "Nama produk")
    category = validate_text(payload, "category", "Kategori")
    supplier = validate_text(payload, "supplier", "Pemasok", required=False)
    unit = validate_text(payload, "unit", "Satuan", required=False, default="pcs") or "pcs"
    min_stock = validate_nonnegative_int(payload.get("min_stock", 5), "Batas stok minimum")
    price = validate_price(payload.get("price", 0))

    product = {
        "sku": sku,
        "name": name,
        "category": category,
        "supplier": supplier,
        "unit": unit,
        "min_stock": min_stock,
        "price": price,
    }
    if include_stock:
        product["stock"] = validate_nonnegative_int(payload.get("stock", 0), "Stok awal")
    return product


def create_app(test_config=None):
    app = Flask(__name__, static_folder="static", template_folder="templates")
    app.config.from_mapping(
        DATABASE=os.environ.get("DATABASE_PATH", str(DEFAULT_DATABASE)),
    )
    if test_config:
        app.config.update(test_config)
    init_database(app.config["DATABASE"])

    def db():
        return database_connection(app.config["DATABASE"])

    def api_error(message, status_code):
        return jsonify({"error": message}), status_code

    @app.get("/")
    def index():
        return render_template("index.html")

    @app.get("/api/health")
    def health():
        return jsonify({"status": "ok", "application": "Stockwise Inventory"}), 200

    @app.get("/api/dashboard")
    def dashboard():
        with db() as connection:
            totals = connection.execute(
                """SELECT COUNT(*) AS total_products,
                          COALESCE(SUM(stock * price), 0) AS inventory_value,
                          SUM(CASE WHEN stock <= min_stock THEN 1 ELSE 0 END) AS low_stock_count,
                          COUNT(DISTINCT category) AS category_count
                   FROM products"""
            ).fetchone()
            low_stock = connection.execute(
                """SELECT * FROM products
                   WHERE stock <= min_stock
                   ORDER BY (min_stock - stock) DESC, name LIMIT 6"""
            ).fetchall()
            categories = connection.execute(
                """SELECT category, COUNT(*) AS product_count,
                          COALESCE(SUM(stock), 0) AS total_units,
                          COALESCE(SUM(stock * price), 0) AS inventory_value
                   FROM products GROUP BY category ORDER BY product_count DESC, category"""
            ).fetchall()
            movements = connection.execute(
                """SELECT * FROM stock_movements ORDER BY id DESC LIMIT 6"""
            ).fetchall()
        return jsonify({
            "data": {
                **row_to_dict(totals),
                "low_stock_products": [product_to_dict(row) for row in low_stock],
                "categories": [row_to_dict(row) for row in categories],
                "recent_movements": [movement_to_dict(row) for row in movements],
            }
        }), 200

    @app.get("/api/categories")
    def categories():
        with db() as connection:
            rows = connection.execute(
                "SELECT category, COUNT(*) AS product_count FROM products GROUP BY category ORDER BY category"
            ).fetchall()
        return jsonify({"data": [row_to_dict(row) for row in rows]}), 200

    @app.get("/api/products")
    def list_products():
        query = request.args.get("q", "").strip()
        category = request.args.get("category", "").strip()
        stock_status = request.args.get("stock", "all").strip()
        conditions, params = [], []
        if query:
            pattern = f"%{query}%"
            conditions.append("(sku LIKE ? OR name LIKE ? OR supplier LIKE ?)")
            params.extend([pattern, pattern, pattern])
        if category:
            conditions.append("category = ?")
            params.append(category)
        if stock_status == "low":
            conditions.append("stock <= min_stock")
        elif stock_status == "healthy":
            conditions.append("stock > min_stock")
        where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""
        with db() as connection:
            rows = connection.execute(
                f"SELECT * FROM products {where_clause} ORDER BY updated_at DESC, id DESC",
                params,
            ).fetchall()
        return jsonify({"data": [product_to_dict(row) for row in rows]}), 200

    @app.get("/api/products/export.csv")
    def export_products():
        with db() as connection:
            rows = connection.execute(
                "SELECT sku, name, category, supplier, stock, min_stock, unit, price FROM products ORDER BY name"
            ).fetchall()
        output = io.StringIO()
        output.write("\ufeff")
        writer = csv.writer(output)
        writer.writerow(["SKU", "Nama Produk", "Kategori", "Pemasok", "Stok", "Batas Minimum", "Satuan", "Harga"])
        for row in rows:
            writer.writerow([row[key] for key in row.keys()])
        return Response(
            output.getvalue(),
            mimetype="text/csv; charset=utf-8",
            headers={"Content-Disposition": "attachment; filename=stockwise-products.csv"},
        )

    @app.post("/api/products")
    def create_product():
        payload = request.get_json(silent=True)
        try:
            product = validate_product_payload(payload, include_stock=True)
        except ValueError as error:
            return api_error(str(error), 400)

        with db() as connection:
            try:
                cursor = connection.execute(
                    """INSERT INTO products
                       (sku, name, category, supplier, unit, stock, min_stock, price)
                       VALUES (:sku, :name, :category, :supplier, :unit, :stock, :min_stock, :price)""",
                    product,
                )
            except sqlite3.IntegrityError:
                return api_error("SKU sudah digunakan. Gunakan SKU yang berbeda.", 409)
            product_id = cursor.lastrowid
            if product["stock"] > 0:
                connection.execute(
                    """INSERT INTO stock_movements
                       (product_id, product_name, sku, change_amount, reason, note)
                       VALUES (?, ?, ?, ?, ?, ?)""",
                    (product_id, product["name"], product["sku"], product["stock"], "Stok awal", "Produk baru"),
                )
            created = connection.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()
        return jsonify({"data": product_to_dict(created)}), 201

    @app.get("/api/products/<int:product_id>")
    def get_product(product_id):
        with db() as connection:
            row = connection.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()
        if row is None:
            return api_error("Produk tidak ditemukan.", 404)
        return jsonify({"data": product_to_dict(row)}), 200

    @app.put("/api/products/<int:product_id>")
    def update_product(product_id):
        payload = request.get_json(silent=True)
        try:
            product = validate_product_payload(payload, include_stock=False)
        except ValueError as error:
            return api_error(str(error), 400)

        with db() as connection:
            existing = connection.execute("SELECT id FROM products WHERE id = ?", (product_id,)).fetchone()
            if existing is None:
                return api_error("Produk tidak ditemukan.", 404)
            try:
                connection.execute(
                    """UPDATE products SET sku = ?, name = ?, category = ?, supplier = ?, unit = ?,
                       min_stock = ?, price = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?""",
                    (product["sku"], product["name"], product["category"], product["supplier"],
                     product["unit"], product["min_stock"], product["price"], product_id),
                )
            except sqlite3.IntegrityError:
                return api_error("SKU sudah digunakan. Gunakan SKU yang berbeda.", 409)
            updated = connection.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()
        return jsonify({"data": product_to_dict(updated)}), 200

    @app.delete("/api/products/<int:product_id>")
    def delete_product(product_id):
        with db() as connection:
            row = connection.execute("SELECT id, name FROM products WHERE id = ?", (product_id,)).fetchone()
            if row is None:
                return api_error("Produk tidak ditemukan.", 404)
            connection.execute("DELETE FROM products WHERE id = ?", (product_id,))
        return jsonify({"message": f"{row['name']} berhasil dihapus."}), 200

    @app.post("/api/products/<int:product_id>/adjust-stock")
    def adjust_stock(product_id):
        payload = request.get_json(silent=True)
        if not isinstance(payload, dict):
            return api_error("Body harus berupa objek JSON.", 400)
        movement_type = payload.get("movement_type")
        if movement_type not in ("in", "out"):
            return api_error("movement_type harus bernilai 'in' atau 'out'.", 400)
        try:
            quantity = validate_positive_int(payload.get("quantity"), "Jumlah")
            note = validate_text(payload, "note", "Catatan", required=False)
        except ValueError as error:
            return api_error(str(error), 400)

        with db() as connection:
            product = connection.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()
            if product is None:
                return api_error("Produk tidak ditemukan.", 404)
            change = quantity if movement_type == "in" else -quantity
            inventory_product = InventoryProduct.from_row(product)
            try:
                new_stock = inventory_product.adjust_stock(change)
            except ValueError as error:
                return api_error(str(error), 400)
            connection.execute(
                "UPDATE products SET stock = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                (new_stock, product_id),
            )
            reason = "Stok masuk" if movement_type == "in" else "Stok keluar"
            movement_cursor = connection.execute(
                """INSERT INTO stock_movements
                   (product_id, product_name, sku, change_amount, reason, note)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (product_id, product["name"], product["sku"], change, reason, note),
            )
            updated = connection.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()
            movement = connection.execute(
                "SELECT * FROM stock_movements WHERE id = ?", (movement_cursor.lastrowid,)
            ).fetchone()
        return jsonify({"data": product_to_dict(updated), "movement": movement_to_dict(movement)}), 200

    @app.get("/api/movements")
    def list_movements():
        try:
            limit = min(max(int(request.args.get("limit", 100)), 1), 500)
        except ValueError:
            return api_error("limit harus berupa angka.", 400)
        with db() as connection:
            rows = connection.execute(
                "SELECT * FROM stock_movements ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
        return jsonify({"data": [movement_to_dict(row) for row in rows]}), 200

    @app.errorhandler(404)
    def not_found(_error):
        return api_error("Halaman atau endpoint tidak ditemukan.", 404)

    @app.errorhandler(405)
    def method_not_allowed(_error):
        return api_error("Metode HTTP tidak diizinkan untuk endpoint ini.", 405)

    @app.errorhandler(500)
    def internal_error(_error):
        app.logger.exception("Kesalahan internal pada aplikasi inventaris.")
        return api_error("Terjadi kesalahan pada server. Coba lagi.", 500)

    return app


app = create_app()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5000"))
    app.run(host="0.0.0.0", port=port)
