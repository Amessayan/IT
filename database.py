"""Схема SQLite и SQL-запросы. Суммы хранятся в копейках (INTEGER)."""
import sqlite3
from datetime import date
from pathlib import Path

DB_PATH = Path(__file__).with_name("finance.db")

SCHEMA = """
CREATE TABLE IF NOT EXISTS categories (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL CHECK (length(trim(name)) > 0),
    type TEXT NOT NULL CHECK (type IN ('income','expense')),
    UNIQUE (name, type),
    UNIQUE (id, type));
CREATE TABLE IF NOT EXISTS transactions (
    id INTEGER PRIMARY KEY,
    type TEXT NOT NULL,
    amount INTEGER NOT NULL CHECK (amount > 0),
    category_id INTEGER NOT NULL,
    date TEXT NOT NULL CHECK (date IS date(date)),
    comment TEXT NOT NULL DEFAULT '',
    FOREIGN KEY (category_id, type) REFERENCES categories (id, type) ON DELETE RESTRICT);
CREATE TABLE IF NOT EXISTS budgets (
    id INTEGER PRIMARY KEY,
    category_id INTEGER REFERENCES categories (id) ON DELETE CASCADE,
    amount INTEGER NOT NULL CHECK (amount > 0),
    month INTEGER NOT NULL CHECK (month BETWEEN 1 AND 12),
    year INTEGER NOT NULL);
CREATE UNIQUE INDEX IF NOT EXISTS budget_total ON budgets (year, month)
    WHERE category_id IS NULL;
CREATE UNIQUE INDEX IF NOT EXISTS budget_category ON budgets (category_id, year, month)
    WHERE category_id IS NOT NULL;
CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
"""

DEFAULTS = {"income": ["Зарплата", "Подработка", "Прочие доходы"],
            "expense": ["Продукты", "Транспорт", "Жильё", "Развлечения", "Прочие расходы"]}


class Database:
    def __init__(self, path: Path = DB_PATH) -> None:
        is_new = not path.exists()
        self.conn = sqlite3.connect(path)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.conn.executescript(SCHEMA)
        if is_new:
            for kind, names in DEFAULTS.items():
                for name in names:
                    self.execute("INSERT INTO categories (name, type) VALUES (?, ?)", (name, kind))

    def query(self, sql: str, params: tuple = ()) -> list[sqlite3.Row]:
        return self.conn.execute(sql, params).fetchall()

    def execute(self, sql: str, params: tuple = ()) -> int:
        with self.conn:  # commit или rollback
            return self.conn.execute(sql, params).rowcount

    def setting(self, key: str, default: str) -> str:
        rows = self.query("SELECT value FROM settings WHERE key = ?", (key,))
        return rows[0]["value"] if rows else default

    def set_setting(self, key: str, value: str) -> None:
        self.execute("INSERT OR REPLACE INTO settings VALUES (?, ?)", (key, value))

    @property
    def currency(self) -> str:
        return self.setting("currency", "₽")

    def categories(self, kind: str | None = None) -> list[sqlite3.Row]:
        return self.query("SELECT * FROM categories WHERE ? IS NULL OR type = ? "
                          "ORDER BY type, name", (kind, kind))

    def transactions(self, start: str = "1900-01-01", end: str = "9999-12-31",
                     kind: str | None = None, category_id: int | None = None,
                     limit: int = -1) -> list[sqlite3.Row]:
        return self.query(
            "SELECT t.*, c.name AS category FROM transactions t "
            "JOIN categories c ON c.id = t.category_id "
            "WHERE t.date BETWEEN ? AND ? AND (? IS NULL OR t.type = ?) "
            "AND (? IS NULL OR t.category_id = ?) "
            "ORDER BY t.date DESC, t.id DESC LIMIT ?",
            (start, end, kind, kind, category_id, category_id, limit))

    def totals(self, start: str = "1900-01-01", end: str = "9999-12-31") -> tuple[int, int]:
        sums = {row["type"]: row["total"] for row in self.query(
            "SELECT type, SUM(amount) AS total FROM transactions "
            "WHERE date BETWEEN ? AND ? GROUP BY type", (start, end))}
        return sums.get("income", 0), sums.get("expense", 0)

    def set_budget(self, category_id: int | None, amount: int, month: int, year: int) -> None:
        with self.conn:
            self.conn.execute("DELETE FROM budgets WHERE category_id IS ? AND month = ? "
                              "AND year = ?", (category_id, month, year))
            self.conn.execute("INSERT INTO budgets (category_id, amount, month, year) "
                              "VALUES (?, ?, ?, ?)", (category_id, amount, month, year))

    def load_demo(self) -> bool:
        """Тестовые данные за 3 месяца; только в базу без операций."""
        if self.query("SELECT 1 FROM transactions LIMIT 1"):
            return False
        sample = [("income", "Зарплата", 90000, 1), ("income", "Подработка", 12000, 15),
                  ("expense", "Жильё", 28000, 3), ("expense", "Продукты", 8500, 5),
                  ("expense", "Транспорт", 3200, 10), ("expense", "Продукты", 9700, 18),
                  ("expense", "Развлечения", 6400, 21)]
        ids = {(c["name"], c["type"]): c["id"] for c in self.categories()}
        today = date.today()
        with self.conn:
            for kind, name, _, _ in sample:
                if (name, kind) not in ids:
                    cursor = self.conn.execute(
                        "INSERT INTO categories (name, type) VALUES (?, ?)", (name, kind))
                    ids[name, kind] = cursor.lastrowid
            for back in range(3):
                year, month = divmod(today.year * 12 + today.month - 1 - back, 12)
                for kind, name, rubles, day in sample:
                    day = min(day, today.day) if back == 0 else day
                    self.conn.execute(
                        "INSERT INTO transactions (type, amount, category_id, date, comment) "
                        "VALUES (?, ?, ?, ?, ?)",
                        (kind, (rubles + back * 300) * 100, ids[name, kind],
                         date(year, month + 1, day).isoformat(), "Демо"))
        for name, rubles in ((None, 60000), ("Продукты", 20000), ("Развлечения", 6000)):
            category_id = ids[name, "expense"] if name else None
            self.set_budget(category_id, rubles * 100, today.month, today.year)
        return True

    def clear(self) -> None:
        with self.conn:
            self.conn.execute("DELETE FROM transactions")
            self.conn.execute("DELETE FROM budgets")
