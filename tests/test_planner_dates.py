import unittest
from datetime import date

from planner_dates import dday_info, deadline_key, month_cells, shift_month


class PlannerDatesTests(unittest.TestCase):
    def test_dday_labels(self):
        today = date(2026, 3, 1)
        for due_date, label, color in (
            ("2026-02-28", "D+1", "gray50"),
            ("2026-03-01", "D-Day", "#e63946"),
            ("2026-03-04", "D-3", "#fd7e14"),
            ("2026-03-05", "D-4", "#2b8a3e"),
        ):
            with self.subTest(due=due_date):
                self.assertEqual(dday_info(due_date, today), (label, color))

    def test_calendar_and_date_picker_share_sunday_first_leap_month(self):
        cells = list(month_cells(2024, 2))
        self.assertEqual(cells[0], (1, 4, date(2024, 2, 1)))
        self.assertEqual(cells[-1], (5, 4, date(2024, 2, 29)))
        self.assertEqual(shift_month(2026, 12, 1), (2027, 1))
        self.assertEqual(shift_month(2027, 1, -1), (2026, 12))
        self.assertEqual(shift_month(1, 1, -1), (1, 1))
        self.assertEqual(shift_month(9999, 12, 1), (9999, 12))

    def test_deadline_sort_uses_date_then_time(self):
        tasks = [
            {"due_date": "2026-03-12", "due_time": "01:00"},
            {"due_date": "2026-03-10", "due_time": "23:59"},
            {"due_date": "2026-03-12", "due_time": "00:05"},
        ]
        self.assertEqual(sorted(tasks, key=deadline_key), [tasks[1], tasks[2], tasks[0]])
