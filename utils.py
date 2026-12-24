"""Ввод, проверка и форматирование данных."""
from collections.abc import Callable
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation

from rich import box
from rich.console import Console
from rich.markup import escape
from rich.panel import Panel
from rich.table import Table

console = Console()
TYPES = {"income": "Доход", "expense": "Расход"}
COLORS = {"income": "green", "expense": "red"}
MAX_AMOUNT = Decimal("1000000000000")


class Cancel(Exception):
    """Пользователь отменил действие."""


def ask(prompt: str, default: str | None = None) -> str:
    hint = f" [dim]({escape(default)})[/]" if default is not None else ""
    value = console.input(f"[cyan]{prompt}[/]{hint}: ").strip()
    if value.lower() in ("q", "й"):
        raise Cancel
    return value or (default or "")


def confirm(prompt: str) -> bool:
    return ask(f"{prompt} [д/н]", "н").lower() in ("д", "да", "y")


def parse_amount(text: str) -> int:
    """Строка -> сумма в копейках (целое число)."""
    try:
        value = Decimal(text.replace(" ", "").replace(",", "."))
    except InvalidOperation:
        raise ValueError("Введите число, например 1500.50")
    if not value.is_finite() or not 0 < value <= MAX_AMOUNT:
        raise ValueError("Сумма должна быть положительной и не больше триллиона")
    if value != value.quantize(Decimal("0.01")):
        raise ValueError("Не более двух знаков после запятой")
    return int(value * 100)


def parse_date(text: str) -> str:
    """ДД.ММ.ГГГГ или ГГГГ-ММ-ДД -> ISO; будущие даты запрещены."""
    for pattern in ("%d.%m.%Y", "%Y-%m-%d"):
        try:
            value = datetime.strptime(text, pattern).date()
        except ValueError:
            continue
        if not date(1900, 1, 1) <= value <= date.today():
            raise ValueError("Дата должна быть от 1900 года до сегодня")
        return value.isoformat()
    raise ValueError("Некорректная дата, формат ДД.ММ.ГГГГ")


def ask_parsed(prompt: str, parser: Callable, default: str | None = None):
    while True:
        try:
            return parser(ask(prompt, default))
        except ValueError as error:
            console.print(f"[yellow]{error}[/]")


def choose(prompt: str, options: dict, default: str | None = None) -> str:
    """Выбор ключа из словаря {ключ: подпись}."""
    for key, label in options.items():
        console.print(f"  [bold]{key}[/]. {escape(str(label))}")
    while (value := ask(prompt, default)) not in options:
        console.print("[yellow]Нет такого пункта.[/]")
    return value


def money(cents: int, currency: str = "") -> str:
    sign = "-" if cents < 0 else ""
    text = f"{Decimal(abs(cents)) / 100:,.2f}".replace(",", " ")
    return f"{sign}{text} {currency}".strip()


def show_date(iso: str) -> str:
    return date.fromisoformat(iso).strftime("%d.%m.%Y")


def make_table(title: str, *columns: str) -> Table:
    table = Table(title=title, box=box.ROUNDED)
    for column in columns:
        table.add_column(column)
    return table


def ask_period() -> tuple[str, str]:
    today = date.today()
    first = today.replace(day=1)
    choice = choose("Период", {"1": "Текущий месяц", "2": "Прошлый месяц",
                               "3": "Текущий год", "4": "Всё время",
                               "5": "Свои даты (для одной даты введите её дважды)"}, "1")
    if choice == "1":
        return first.isoformat(), today.isoformat()
    if choice == "2":
        end = first - timedelta(days=1)
        return end.replace(day=1).isoformat(), end.isoformat()
    if choice == "3":
        return today.replace(month=1, day=1).isoformat(), today.isoformat()
    if choice == "4":
        return "1900-01-01", today.isoformat()
    while True:
        start = ask_parsed("С даты", parse_date)
        end = ask_parsed("По дату", parse_date, show_date(start))
        if start <= end:
            return start, end
        console.print("[yellow]Начало периода позже конца.[/]")


def menu(title: str, items: dict[str, tuple[str, Callable]],
         header: Callable | None = None, back: str = "Назад") -> None:
    """Общий цикл меню с обработкой ошибок."""
    while True:
        console.rule(f"[bold blue]{title}")
        if header:
            header()
        lines = [f"[bold]{key}[/]. {label}" for key, (label, _) in items.items()]
        console.print(Panel("\n".join(lines + [f"[bold]0[/]. {back}"])))
        console.print("[dim]q — отменить текущее действие[/]")
        try:
            choice = ask("Ваш выбор")
            if choice == "0":
                return
            if choice in items:
                items[choice][1]()
            else:
                console.print("[yellow]Нет такого пункта.[/]")
        except Cancel:
            console.print("[dim]Действие отменено.[/]")
        except Exception as error:  # ошибка действия не должна закрывать программу
            console.print(f"[bold red]Ошибка:[/] {escape(str(error))}")
