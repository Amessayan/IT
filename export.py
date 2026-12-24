"""Экспорт в CSV и текстовый отчёт."""
import csv
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from database import Database
from statistics import expenses_by_category
from utils import TYPES, ask_period, console, money, show_date

EXPORT_DIR = Path(__file__).with_name("exports")


def new_path(prefix: str, suffix: str) -> Path:
    EXPORT_DIR.mkdir(exist_ok=True)
    return EXPORT_DIR / f"{prefix}_{datetime.now():%Y%m%d_%H%M%S_%f}.{suffix}"


def safe(text: str) -> str:
    """Защита от выполнения формул при открытии CSV в Excel."""
    return "'" + text if text.startswith(("=", "+", "-", "@")) else text


def to_csv(db: Database) -> None:
    rows = db.transactions(*ask_period())
    path = new_path("operations", "csv")
    with path.open("w", newline="", encoding="utf-8-sig") as file:
        writer = csv.writer(file, delimiter=";")
        writer.writerow(["ID", "Дата", "Тип", "Категория", "Сумма", "Комментарий"])
        for t in rows:
            writer.writerow([t["id"], show_date(t["date"]), TYPES[t["type"]],
                             safe(t["category"]), Decimal(t["amount"]) / 100, safe(t["comment"])])
    console.print(f"[green]Экспортировано: {len(rows)}[/]\n{path}")


def report(db: Database) -> None:
    start, end = ask_period()
    income, expense = db.totals(start, end)
    all_income, all_expense = db.totals()
    cur = db.currency
    lines = ["ФИНАНСОВЫЙ ОТЧЁТ", f"Период: {show_date(start)} — {show_date(end)}", "",
             f"Доходы: {money(income, cur)}", f"Расходы: {money(expense, cur)}",
             f"Разница: {money(income - expense, cur)}",
             f"Баланс за всё время: {money(all_income - all_expense, cur)}", "",
             "Расходы по категориям:"]
    rows = expenses_by_category(db, start, end)
    lines += [f"  {name}: {money(value, cur)} ({share:.1f}%)" for name, value, share in rows]
    if not rows:
        lines.append("  расходов нет")
    path = new_path("report", "txt")
    path.write_text("\n".join(lines), encoding="utf-8")
    console.print("\n".join(lines), markup=False)
    console.print(f"Сохранено: {path}", markup=False)
