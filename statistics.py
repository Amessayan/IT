"""Финансовая аналитика."""
from decimal import Decimal

from rich.panel import Panel

from database import Database
from utils import ask_period, console, escape, make_table, money, show_date


def expenses_by_category(db: Database, start: str, end: str) -> list[tuple[str, int, Decimal]]:
    totals: dict[str, int] = {}
    for t in db.transactions(start, end, "expense"):
        totals[t["category"]] = totals.get(t["category"], 0) + t["amount"]
    whole = sum(totals.values())
    return [(name, value, Decimal(value) * 100 / whole)
            for name, value in sorted(totals.items(), key=lambda item: -item[1])]


def summary(db: Database, start: str = "1900-01-01", end: str = "9999-12-31") -> Panel:
    income, expense = db.totals(start, end)
    all_income, all_expense = db.totals()
    cur = db.currency
    return Panel(f"[green]Доходы: {money(income, cur)}[/]\n"
                 f"[red]Расходы: {money(expense, cur)}[/]\n"
                 f"Разница за период: {money(income - expense, cur)}\n"
                 f"[bold]Текущий баланс: {money(all_income - all_expense, cur)}[/]",
                 title="Финансовая сводка", expand=False)


def run(db: Database) -> None:
    start, end = ask_period()
    console.rule(f"Анализ: {show_date(start)} — {show_date(end)}")
    console.print(summary(db, start, end))
    rows = expenses_by_category(db, start, end)
    if not rows:
        console.print("[dim]За период нет расходов.[/]")
        return
    table = make_table("Расходы по категориям", "Категория", "Сумма", "Доля", "Диаграмма")
    for name, value, share in rows:
        table.add_row(escape(name), money(value, db.currency), f"{share:.1f}%",
                      "[red]" + "█" * max(1, int(share / 5)) + "[/]")
    console.print(table)
    top = [escape(name) for name, value, _ in rows if value == rows[0][1]]
    console.print(f"Самая затратная категория: [bold red]{', '.join(top)}[/]")
