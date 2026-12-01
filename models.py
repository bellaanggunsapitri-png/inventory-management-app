"""Model domain Stockwise: encapsulation, inheritance, dan polymorphism."""


class Product:
    """Data dasar produk dengan atribut privat (enkapsulasi)."""

    def __init__(self, product_id, sku, name, category, supplier=""):
        self.__id = product_id
        self.__sku = sku
        self.__name = name
        self.__category = category
        self.__supplier = supplier or ""

    @property
    def id(self):
        return self.__id

    @property
    def sku(self):
        return self.__sku

    @property
    def name(self):
        return self.__name

    @property
    def category(self):
        return self.__category

    @property
    def supplier(self):
        return self.__supplier

    def to_dict(self):
        """Representasi dasar produk; ditimpa oleh kelas turunan."""
        return {
            "id": self.__id,
            "sku": self.__sku,
            "name": self.__name,
            "category": self.__category,
            "supplier": self.__supplier,
        }


class InventoryProduct(Product):
    """Produk inventaris yang menambahkan stok, harga, dan status restock."""

    def __init__(self, product_id, sku, name, category, supplier, unit, stock, min_stock, price):
        super().__init__(product_id, sku, name, category, supplier)
        self.__unit = unit or "pcs"
        self.__stock = int(stock)
        self.__min_stock = int(min_stock)
        self.__price = float(price)

    @classmethod
    def from_row(cls, row):
        """Membuat objek domain dari satu baris hasil query SQLite."""
        return cls(
            product_id=row["id"], sku=row["sku"], name=row["name"],
            category=row["category"], supplier=row["supplier"], unit=row["unit"],
            stock=row["stock"], min_stock=row["min_stock"], price=row["price"],
        )

    @property
    def unit(self):
        return self.__unit

    @property
    def stock(self):
        return self.__stock

    @property
    def min_stock(self):
        return self.__min_stock

    @property
    def price(self):
        return self.__price

    @property
    def is_low_stock(self):
        return self.__stock <= self.__min_stock

    @property
    def inventory_value(self):
        return self.__stock * self.__price

    def adjust_stock(self, change):
        """Atur jumlah stok; stok tidak boleh menjadi bilangan negatif."""
        if type(change) is not int:
            raise ValueError("Perubahan stok harus berupa bilangan bulat.")
        new_stock = self.__stock + change
        if new_stock < 0:
            raise ValueError("Stok keluar melebihi stok yang tersedia.")
        self.__stock = new_stock
        return self.__stock

    def to_dict(self):
        """Override (polymorphism): sertakan informasi khusus inventaris."""
        product_data = super().to_dict()
        product_data.update({
            "unit": self.__unit,
            "stock": self.__stock,
            "min_stock": self.__min_stock,
            "price": self.__price,
            "is_low_stock": self.is_low_stock,
            "stock_status": "low" if self.is_low_stock else "healthy",
            "inventory_value": self.inventory_value,
        })
        return product_data


class StockMovement:
    """Mewakili catatan barang masuk atau barang keluar."""

    def __init__(self, movement_id, product_id, product_name, sku,
                 change_amount, reason, note, created_at):
        self.__id = movement_id
        self.__product_id = product_id
        self.__product_name = product_name
        self.__sku = sku
        self.__change_amount = int(change_amount)
        self.__reason = reason
        self.__note = note or ""
        self.__created_at = created_at

    @classmethod
    def from_row(cls, row):
        return cls(
            movement_id=row["id"], product_id=row["product_id"],
            product_name=row["product_name"], sku=row["sku"],
            change_amount=row["change_amount"], reason=row["reason"],
            note=row["note"], created_at=row["created_at"],
        )

    def to_dict(self):
        return {
            "id": self.__id,
            "product_id": self.__product_id,
            "product_name": self.__product_name,
            "sku": self.__sku,
            "change_amount": self.__change_amount,
            "reason": self.__reason,
            "note": self.__note,
            "created_at": self.__created_at,
        }
