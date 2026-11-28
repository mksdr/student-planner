import calendar
from datetime import date, datetime


def parse_date(value):
    return datetime.strptime(value, "%Y-%m-%d").date()


def parse_time(value):
    return datetime.strptime(value, "%H:%M").time()


def deadline_key(task):
    # DataManager normalizes stored dates and times before the views read them.
    return task["due_date"], task["due_time"]


def dday_info(due_date, today):
    days = (parse_date(due_date) - today).days
    if days < 0:
        return f"D+{-days}", "gray50"
    if days == 0:
        return "D-Day", "#e63946"
    return f"D-{days}", "#fd7e14" if days <= 3 else "#2b8a3e"


def shift_month(year, month, step):
    index = (year - 1) * 12 + month - 1 + step
    if not 0 <= index < 9999 * 12:
        return year, month
    year_index, month_index = divmod(index, 12)
    return year_index + 1, month_index + 1


def month_cells(year, month):
    first_weekday, days = calendar.monthrange(year, month)
    start = (first_weekday + 1) % 7
    for day in range(1, days + 1):
        row, column = divmod(start + day - 1, 7)
        yield row + 1, column, date(year, month, day)
