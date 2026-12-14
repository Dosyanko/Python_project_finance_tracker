from datetime import date, timedelta


def month_shift(first_day: date, delta: int) -> date:
    m = first_day.month - 1 + delta
    return date(first_day.year + m // 12, m % 12 + 1, 1)


def month_end(first_day: date) -> date:
    return month_shift(first_day, 1) - timedelta(days=1)


def parse_month(value: str | None, default: date | None = None) -> date:
    if value:
        try:
            year, month = value.split("-")
            return date(int(year), int(month), 1)
        except ValueError:
            pass
    return (default or date.today()).replace(day=1)


def month_param(first_day: date) -> str:
    return first_day.strftime("%Y-%m")
