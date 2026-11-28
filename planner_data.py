import re
from copy import deepcopy

from planner_dates import parse_date, parse_time

DAYS = {"mon": "월요일", "tue": "화요일", "wed": "수요일", "thu": "목요일", "fri": "금요일"}
PERIODS = 7
THEMES = ("system", "light", "dark")
DEFAULT_COLORS = {
    "국어": "#FF6B6B",
    "수학 II": "#FF922B",
    "영어": "#51CF66",
    "정보": "#CC5DE8",
    "물리 I": "#339AF0",
}
SUBJECT_PALETTE = (*DEFAULT_COLORS.values(), "#FCC419", "#845EF7", "#F06595", "#20C997", "#94D82D")


class DataError(Exception):
    """An operation that the UI can report without losing the user's input."""


def empty_period():
    return {"subject": "", "teacher": ""}


def default_settings():
    return {
        "theme": "system",
        "subject_colors": DEFAULT_COLORS.copy(),
        "timetable": {day: [empty_period() for _ in range(PERIODS)] for day in DAYS},
    }


def require_type(value, expected, field):
    if not isinstance(value, expected):
        raise DataError(f"{field} 형식이 올바르지 않습니다.")
    if expected is str:
        try:
            value.encode("utf-8")
        except UnicodeEncodeError as error:
            raise DataError(f"{field}에 읽을 수 없는 문자가 있습니다.") from error
    return value


def normalize_task(task, field):
    require_type(task, dict, field)
    for key in ("id", "subject", "title", "due_date"):
        value = require_type(task.get(key), str, f"{field}.{key}")
        if not value.strip():
            raise DataError(f"{field}.{key} 값이 비어 있습니다.")

    time = require_type(task.get("due_time", "23:59"), str, f"{field}.due_time")
    try:
        task["due_date"] = parse_date(task["due_date"].strip()).isoformat()
        task["due_time"] = parse_time(time.strip()).isoformat(timespec="minutes")
    except ValueError as error:
        raise DataError(f"{field}의 마감 날짜 또는 시간이 올바르지 않습니다.") from error

    require_type(task.setdefault("description", ""), str, f"{field}.description")
    for key in ("priority", "completed"):
        require_type(task.setdefault(key, False), bool, f"{field}.{key}")
    checklist = require_type(task.setdefault("checklist", []), list, f"{field}.checklist")
    for index, item in enumerate(checklist, 1):
        item_field = f"{field}.checklist[{index}]"
        require_type(item, dict, item_field)
        require_type(item.get("item"), str, f"{item_field}.item")
        require_type(item.setdefault("done", False), bool, f"{item_field}.done")


def normalize_tasks(tasks):
    normalized = deepcopy(require_type(tasks, list, "일정 목록"))
    ids = set()
    for index, task in enumerate(normalized, 1):
        normalize_task(task, f"일정 {index}")
        if task["id"] in ids:
            raise DataError(f"일정 {index}의 ID가 중복되었습니다.")
        ids.add(task["id"])
    return normalized


def normalize_settings(settings):
    normalized = deepcopy(require_type(settings, dict, "설정"))
    theme = require_type(normalized.setdefault("theme", "system"), str, "테마").lower()
    if theme not in THEMES:
        raise DataError("테마는 system, light, dark 중 하나여야 합니다.")
    normalized["theme"] = theme

    colors = require_type(
        normalized.setdefault("subject_colors", DEFAULT_COLORS.copy()), dict, "과목 색상"
    )
    for subject, color in colors.items():
        require_type(subject, str, "과목 색상의 과목명")
        if not isinstance(color, str) or not re.fullmatch(r"#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})", color):
            raise DataError(f"'{subject}' 과목의 색상은 #RGB 또는 #RRGGBB 형식이어야 합니다.")

    timetable = require_type(normalized.setdefault("timetable", {}), dict, "시간표")
    for day, label in DAYS.items():
        periods = require_type(timetable.setdefault(day, []), list, label)
        if len(periods) > PERIODS:
            raise DataError(f"{label} 시간표가 {PERIODS}교시를 초과합니다.")
        for index, cell in enumerate(periods, 1):
            field = f"{label} {index}교시"
            require_type(cell, dict, field)
            require_type(cell.setdefault("subject", ""), str, f"{field} 과목")
            require_type(cell.setdefault("teacher", ""), str, f"{field} 교사")
        periods.extend(empty_period() for _ in range(PERIODS - len(periods)))
    return normalized
