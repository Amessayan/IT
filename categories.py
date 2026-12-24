"""Управление категориями."""
import sqlite3

from database import Database
from utils import COLORS, TYPES, ask, choose, confirm, console, escape, make_table, menu


def pick_category(db: Database, kind: str | None = None, default: int | None = None,
                  exclude: int | None = None) -> int:
    options = {str(c["id"]): f"{c['name']} ({TYPES[c['type']]})"
               for c in db.categories(kind) if c["id"] != exclude}
    if not options:
        raise ValueError("Нет подходящих категорий, сначала создайте новую")
    return int(choose("Категория", options, str(default) if default else None))


def show(db: Database) -> None:
    table = make_table("Категории", "ID", "Название", "Тип")
    for c in db.categories():
        table.add_row(str(c["id"]), escape(c["name"]), TYPES[c["type"]], style=COLORS[c["type"]])
    console.print(table)


def save(db: Database, sql: str, params: tuple) -> None:
    try:
        db.execute(sql, params)
        console.print("[green]Сохранено.[/]")
    except sqlite3.IntegrityError:
        console.print("[yellow]Название пустое или такая категория уже есть.[/]")


def create(db: Database) -> None:
    kind = "income" if choose("Тип", {"1": "Доход", "2": "Расход"}) == "1" else "expense"
    save(db, "INSERT INTO categories (name, type) VALUES (?, ?)", (ask("Название"), kind))


def rename(db: Database) -> None:
    category_id = pick_category(db)
    save(db, "UPDATE categories SET name = ? WHERE id = ?", (ask("Новое название"), category_id))


def delete(db: Database) -> None:
    category_id = pick_category(db)
    kind = db.query("SELECT type FROM categories WHERE id = ?", (category_id,))[0]["type"]
    used = len(db.transactions(category_id=category_id))
    target = None
    if used:
        console.print(f"[yellow]Связанных операций: {used}. Их нужно перенести.[/]")
        target = pick_category(db, kind, exclude=category_id)
    if not confirm("Удалить категорию вместе с её лимитами?"):
        return
    with db.conn:  # перенос и удаление — одна транзакция
        if target:
            db.conn.execute("UPDATE transactions SET category_id = ? WHERE category_id = ?",
                            (target, category_id))
        db.conn.execute("DELETE FROM categories WHERE id = ?", (category_id,))
    console.print("[green]Категория удалена.[/]")


def run(db: Database) -> None:
    menu("Категории", {"1": ("Список", lambda: show(db)), "2": ("Создать", lambda: create(db)),
                       "3": ("Переименовать", lambda: rename(db)),
                       "4": ("Удалить", lambda: delete(db))})
