"""Доходы и расходы: добавление, просмотр, изменение, поиск."""
import sqlite3
from datetime import date

import budget
from categories import pick_category
from database import Database
from utils import (COLORS, TYPES, ask, ask_parsed, ask_period, choose, confirm, console,
                   escape, make_table, money, parse_amount, parse_date, show_date)


def show_table(db: Database, rows: list[sqlite3.Row], title: str = "Операции") -> None:
    if not rows:
        console.print("[dim]Операций не найдено.[/]")
        return
    table = make_table(title, "ID", "Дата", "Тип", "Категория", "Сумма", "Комментарий")
    for t in rows:
        table.add_row(str(t["id"]), show_date(t["date"]), TYPES[t["type"]], escape(t["category"]),
                      money(t["amount"], db.currency), escape(t["comment"]),
                      style=COLORS[t["type"]])
    console.print(table)


def add(db: Database, kind: str) -> None:
    console.rule(f"[{COLORS[kind]}]Новый {TYPES[kind].lower()}")
    amount = ask_parsed("Сумма", parse_amount)
    category_id = pick_category(db, kind)
    day = ask_parsed("Дата", parse_date, date.today().strftime("%d.%m.%Y"))
    comment = ask("Комментарий")
    db.execute("INSERT INTO transactions (type, amount, category_id, date, comment) "
               "VALUES (?, ?, ?, ?, ?)", (kind, amount, category_id, day, comment))
    console.print("[green]Операция добавлена.[/]")
    if kind == "expense":
        budget.alerts(db, day, category_id)


def find_by_id(db: Database) -> sqlite3.Row:
    number = ask_parsed("ID операции", int)
    for row in db.transactions():
        if row["id"] == number:
            return row
    raise ValueError("Операция не найдена")


def edit(db: Database) -> None:
    old = find_by_id(db)
    show_table(db, [old])
    amount = ask_parsed("Сумма", parse_amount, money(old["amount"]))
    category_id = pick_category(db, old["type"], old["category_id"])
    day = ask_parsed("Дата", parse_date, show_date(old["date"]))
    comment = ask("Комментарий (- чтобы очистить)", old["comment"])
    db.execute("UPDATE transactions SET amount = ?, category_id = ?, date = ?, comment = ? "
               "WHERE id = ?",
               (amount, category_id, day, "" if comment == "-" else comment, old["id"]))
    console.print("[green]Изменения сохранены.[/]")
    if old["type"] == "expense":
        budget.alerts(db, day, category_id)


def delete(db: Database) -> None:
    row = find_by_id(db)
    show_table(db, [row])
    if confirm("Удалить операцию?"):
        db.execute("DELETE FROM transactions WHERE id = ?", (row["id"],))
        console.print("[green]Удалено.[/]")


def recent(db: Database) -> None:
    show_table(db, db.transactions(limit=10), "Последние 10 операций")


def search(db: Database) -> None:
    start, end = ask_period()
    choice = choose("Тип", {"1": "Все", "2": "Доходы", "3": "Расходы"}, "1")
    kind = {"1": None, "2": "income", "3": "expense"}[choice]
    category_id = pick_category(db, kind) if confirm("Фильтровать по категории?") else None
    show_table(db, db.transactions(start, end, kind, category_id), "Результаты поиска")
