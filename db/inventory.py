# Standard Library
import sqlite3
from pathlib import Path

# First Party
from constants import FILAMENTS
from utils.logger import get_logger

logger = get_logger("db.inventory")

DB_PATH = Path(__file__).resolve().parent / "inventory.db"
DEFAULT_MATERIAL = FILAMENTS[0] if FILAMENTS else "PLA"

CREATE_TABLE_SQL = f"""
CREATE TABLE IF NOT EXISTS inventory_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    item_name TEXT NOT NULL,
    quantity INTEGER NOT NULL DEFAULT 0,
    price REAL NOT NULL DEFAULT 0.0,
    status TEXT NOT NULL DEFAULT 'In Stock',
    material TEXT NOT NULL DEFAULT '{DEFAULT_MATERIAL}'
)
"""

SAMPLE_ITEMS = [
    ("PLA Filament", 25, 500.0, "In Stock", DEFAULT_MATERIAL),
    ("Resin", 12, 50.0, "In Stock", DEFAULT_MATERIAL),
    ("Build Plate", 3, 10.0, "Low", DEFAULT_MATERIAL),
]


def get_connection():
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    return connection


def initialize_db():
    with get_connection() as conn:
        conn.execute(CREATE_TABLE_SQL)
        existing_columns = [
            row[1]
            for row in conn.execute("PRAGMA table_info(inventory_items)").fetchall()
        ]
        if "material" not in existing_columns:
            conn.execute(
                f"ALTER TABLE inventory_items ADD COLUMN material TEXT NOT NULL DEFAULT '{DEFAULT_MATERIAL}'"
            )
        cursor = conn.execute("SELECT COUNT(1) FROM inventory_items")
        count = cursor.fetchone()[0]
        if count == 0:
            conn.executemany(
                "INSERT INTO inventory_items (item_name, quantity, price, status, material) VALUES (?, ?, ?, ?, ?)",
                SAMPLE_ITEMS,
            )
            conn.commit()


def get_all_items():
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT id, item_name, quantity, price, status, material FROM inventory_items ORDER BY item_name"
        ).fetchall()
    return rows


def item_exists(item_name: str, exclude_id: int = None) -> bool:
    with get_connection() as conn:
        if exclude_id is None:
            cursor = conn.execute(
                "SELECT 1 FROM inventory_items WHERE item_name = ? COLLATE NOCASE LIMIT 1",
                (item_name,),
            )
        else:
            cursor = conn.execute(
                "SELECT 1 FROM inventory_items WHERE item_name = ? COLLATE NOCASE AND id != ? LIMIT 1",
                (item_name, exclude_id),
            )
        return cursor.fetchone() is not None


def add_item(item_name: str, quantity: int, price: float, status: str, material: str):
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO inventory_items (item_name, quantity, price, status, material) VALUES (?, ?, ?, ?, ?)",
            (item_name, quantity, price, status, material),
        )
        conn.commit()
    logger.info(
        f"Inventory item added: {item_name}",
        extra={"item": item_name, "quantity": quantity},
    )


def update_item(
    item_id: int,
    item_name: str,
    quantity: int,
    price: float,
    status: str,
    material: str,
):
    with get_connection() as conn:
        conn.execute(
            "UPDATE inventory_items SET item_name = ?, quantity = ?, price = ?, status = ?, material = ? WHERE id = ?",
            (item_name, quantity, price, status, material, item_id),
        )
        conn.commit()
    logger.info(
        f"Inventory item updated: {item_name}",
        extra={"item_id": item_id, "item": item_name, "quantity": quantity},
    )


def delete_item(item_id: int):
    """Delete an inventory item by id."""
    with get_connection() as conn:
        conn.execute("DELETE FROM inventory_items WHERE id = ?", (item_id,))
        conn.commit()
    logger.info(f"Inventory item deleted", extra={"item_id": item_id})


def reduce_item_quantity(item_name: str, amount: int) -> bool:
    """Decrease inventory quantity for the given item by amount.

    Returns True if the item existed and was updated, False otherwise.
    Quantity will not go below zero.
    """
    if amount <= 0:
        return False
    with get_connection() as conn:
        row = conn.execute(
            "SELECT id, quantity FROM inventory_items WHERE item_name = ? COLLATE NOCASE LIMIT 1",
            (item_name,),
        ).fetchone()
        if row is None:
            return False
        item_id = row[0]
        current_qty = int(row[1])
        new_qty = max(0, current_qty - int(amount))
        conn.execute(
            "UPDATE inventory_items SET quantity = ? WHERE id = ?",
            (new_qty, item_id),
        )
        conn.commit()
    logger.info(
        f"Inventory reduced for item: {item_name}",
        extra={
            "item": item_name,
            "amount": amount,
            "previous": current_qty,
            "new": new_qty,
        },
    )
    return True


def reduce_inventory_for_items(items: list) -> None:
    """Reduce quantities in inventory for a list of items.

    Items should be iterable of (item_name, quantity, price) or dict-like.
    Missing inventory items are skipped.
    """
    for entry in items:
        try:
            item_name = entry[0]
            quantity = int(entry[1])
        except Exception:
            # Try dict-like access
            item_name = entry.get("name") if hasattr(entry, "get") else None
            quantity = (
                int(entry.get("quantity", entry.get("qty", 0)))
                if hasattr(entry, "get")
                else 0
            )
        if item_name and quantity > 0:
            reduce_item_quantity(item_name, quantity)
            logger.debug(
                "Processed inventory reduction entry",
                extra={"item": item_name, "quantity": quantity},
            )
