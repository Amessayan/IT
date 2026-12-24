"""Месячный бюджет и лимиты по категориям."""
import calendar
from datetime import date, datetime
from decimal import Decimal

from categories import pick_category
from database import Database
from utils import (ask_parsed, choose, confirm, console, escape, make_table, menu, money,
                   parse_amount)


def parse_month(text: str) -> date:
    try:
        return datetime.strptime(text, "%m.%Y").date()
    except ValueError:
        raise ValueError("Формат ММ.ГГГГ")


def ask_month() -> date:
    return ask_parsed("Месяц", parse_month, date.today().strftime("%m.%Y"))


def statuses(db: Database, month: date) -> list[tuple]:
    """(id категории, название, лимит, потрачено, процент, статус)."""
    last = month.replace(day=calendar.monthrange(month.year, month.month)[1])
    warn = int(db.setting("warn", "80"))
    result = []
    for b in db.query("SELECT b.*, c.name FROM budgets b LEFT JOIN categories c "
                      "ON c.id = b.category_id WHERE month = ? AND year = ? "
                      "ORDER BY c.name", (month.month, month.year)):
        spent = sum(t["amount"] for t in db.transactions(
            month.replace(day=1).isoformat(), last.isoformat(), "expense", b["category_id"]))
        percent = Decimal(spent) * 100 / b["amount"]
        if spent > b["amount"]:
            state = "[bold red]Превышен[/]"
        elif percent >= warn:
            state = "[yellow]Близко к лимиту[/]"
        else:
            state = "[green]В норме[/]"
        result.append((b["category_id"], b["name"] or "Общий бюджет",
                       b["amount"], spent, percent, state))
    return result


def show(db: Database, month: date | None = None) -> None:
    month = month or ask_month()
    table = make_table(f"Бюджет за {month:%m.%Y}", "Статья", "Лимит", "Потрачено",
                       "Остаток", "Использовано", "Статус")
    for _, name, limit, spent, percent, state in statuses(db, month):
        table.add_row(escape(name), money(limit), money(spent), money(limit - spent),
                      f"{percent:.1f}%", state)
    console.print(table if table.row_count else "[dim]Бюджет на этот месяц не задан.[/]")


def alerts(db: Database, iso_date: str, category_id: int) -> None:
    """Предупреждения после добавления или изменения расхода."""
    for cat, name, _, _, percent, state in statuses(db, date.fromisoformat(iso_date)):
        if cat in (None, category_id) and "норме" not in state:
            console.print(f"⚠ {escape(name)}: {state} ({percent:.1f}%)")


def set_limit(db: Database, by_category: bool) -> None:
    category_id = pick_category(db, "expense") if by_category else None
    month = ask_month()
    amount = ask_parsed("Лимит", parse_amount)
    db.set_budget(category_id, amount, month.month, month.year)
    console.print("[green]Лимит установлен.[/]")


def remove(db: Database) -> None:
    month = ask_month()
    options = {str(i): row[1] for i, row in enumerate(statuses(db, month), 1)}
    if not options:
        console.print("[dim]Удалять нечего.[/]")
        return
    cat = statuses(db, month)[int(choose("Какой лимит удалить", options)) - 1][0]
    if confirm("Удалить?"):
        db.execute("DELETE FROM budgets WHERE category_id IS ? AND month = ? AND year = ?",
                   (cat, month.month, month.year))


def run(db: Database) -> None:
    menu("Бюджет", {"1": ("Состояние", lambda: show(db)),
                    "2": ("Месячный бюджет", lambda: set_limit(db, False)),
                    "3": ("Лимит по категории", lambda: set_limit(db, True)),
                    "4": ("Удалить лимит", lambda: remove(db))})
