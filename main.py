"""Точка входа Personal Finance Tracker."""
import sqlite3
from datetime import date

from rich.panel import Panel

import budget
import categories
import export
import statistics
import transactions
from database import Database
from utils import Cancel, ask, ask_parsed, confirm, console, menu


def dashboard(db: Database) -> None:
    today = date.today()
    console.print(statistics.summary(db, today.replace(day=1).isoformat(), today.isoformat()))
    budget.show(db, today.replace(day=1))


def parse_percent(text: str) -> int:
    if not text.isdecimal() or not 1 <= int(text) <= 100:
        raise ValueError("Введите целое число от 1 до 100")
    return int(text)


def load_demo(db: Database) -> None:
    ok = db.load_demo()
    console.print("[green]Демо-данные добавлены.[/]" if ok
                  else "[yellow]В базе уже есть операции, демо не добавлено.[/]")


def clear(db: Database) -> None:
    if confirm("Удалить ВСЕ операции и бюджеты?") and ask("Напишите УДАЛИТЬ") == "УДАЛИТЬ":
        db.clear()
        console.print("[green]Данные очищены.[/]")


def settings(db: Database) -> None:
    menu("Настройки", {
        "1": ("Валюта", lambda: db.set_setting("currency", ask("Обозначение", db.currency)[:5])),
        "2": ("Порог предупреждения, %", lambda: db.set_setting("warn", str(ask_parsed(
            "Порог", parse_percent, db.setting("warn", "80"))))),
        "3": ("Загрузить демо-данные", lambda: load_demo(db)),
        "4": ("Очистить данные", lambda: clear(db))})


def main() -> None:
    try:
        db = Database()
    except sqlite3.Error as error:
        console.print(f"Не удалось открыть базу данных: {error}", markup=False)
        return
    console.print(Panel("[bold cyan]Personal Finance Tracker[/]\nУчёт личных финансов"))
    history = {"1": ("Все операции", lambda: transactions.show_table(db, db.transactions())),
               "2": ("Последние", lambda: transactions.recent(db)),
               "3": ("Редактировать", lambda: transactions.edit(db)),
               "4": ("Удалить", lambda: transactions.delete(db))}
    exports = {"1": ("Операции в CSV", lambda: export.to_csv(db)),
               "2": ("Текстовый отчёт", lambda: export.report(db))}
    try:
        menu("Главное меню", {
            "1": ("[green]Добавить доход[/]", lambda: transactions.add(db, "income")),
            "2": ("[red]Добавить расход[/]", lambda: transactions.add(db, "expense")),
            "3": ("История операций", lambda: menu("История", history)),
            "4": ("Управление категориями", lambda: categories.run(db)),
            "5": ("Финансовая статистика", lambda: statistics.run(db)),
            "6": ("Управление бюджетом", lambda: budget.run(db)),
            "7": ("Поиск операций", lambda: transactions.search(db)),
            "8": ("Экспорт данных", lambda: menu("Экспорт", exports)),
            "9": ("Настройки", lambda: settings(db)),
        }, header=lambda: dashboard(db), back="Выход")
    except (KeyboardInterrupt, EOFError, Cancel):
        console.print()
    finally:
        db.conn.close()
        console.print("До свидания!")


if __name__ == "__main__":
    main()
