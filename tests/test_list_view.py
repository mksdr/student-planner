import unittest
from datetime import date
from types import SimpleNamespace
from unittest.mock import patch

from views.list_view import ListView


class FakeWidget:
    def __init__(self, *args, **kwargs):
        self.kwargs = kwargs

    def pack(self, *args, **kwargs):
        pass

    def pack_propagate(self, *args, **kwargs):
        pass


class FakeVariable:
    def __init__(self, value=False):
        self.value = value

    def get(self):
        return self.value


class ListViewTests(unittest.TestCase):
    def test_task_without_checklist_still_renders_edit_button(self):
        buttons = []

        def make_button(*args, **kwargs):
            widget = FakeWidget(*args, **kwargs)
            buttons.append(widget)
            return widget

        clicks = SimpleNamespace(bind=lambda widgets, task_id: None)
        view = SimpleNamespace(
            list_container=FakeWidget(),
            data_manager=SimpleNamespace(
                settings={"subject_colors": {}},
                tasks_editable=True,
            ),
            clicks=clicks,
            toggle_task_complete=lambda task_id, variable: None,
            open_task_edit_dialog=lambda task_id: None,
            open_task_view_dialog=lambda task_id: None,
        )
        task = {
            "id": "task-1",
            "subject": "수학",
            "title": "문제 풀이",
            "due_date": "2026-11-28",
            "due_time": "23:59",
            "priority": False,
            "completed": False,
            "checklist": [],
        }

        with patch.multiple(
            "views.list_view.ctk",
            CTkFrame=FakeWidget,
            CTkCheckBox=FakeWidget,
            CTkLabel=FakeWidget,
            CTkButton=make_button,
            CTkFont=FakeWidget,
            BooleanVar=FakeVariable,
        ):
            ListView.render_task_card(view, task, date(2026, 11, 28))

        self.assertIn("✎", [button.kwargs.get("text") for button in buttons])


if __name__ == "__main__":
    unittest.main()
