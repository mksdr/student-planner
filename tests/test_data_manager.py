import json
import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from data_manager import DataManager, atomic_write
from planner_data import DAYS, PERIODS, DataError, default_settings

LEGACY_TASK = {
    "id": "task_20260309040500123456",
    "subject": "생명과학",
    "title": "자료 조사",
    "due_date": "2026-3-9",
    "due_time": "4:5",
    "checklist": [{"item": "자료 읽기", "done": False, "extra": "유지"}],
    "extra": {"origin": "legacy"},
}


class DataManagerTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        # Match DataManager’s canonical paths when Windows supplies a short temp path.
        self.folder = Path(directory.name).resolve()
        self.tasks_path = self.folder / "tasks.json"
        self.settings_path = self.folder / "settings.json"

    def open_manager(self):
        manager = DataManager(self.folder)
        self.addCleanup(manager.close)
        return manager

    def write_json(self, path, value):
        path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")

    def test_atomic_write_syncs_directory_after_replacement(self):
        path = self.folder / "example.json"
        with patch("data_manager.sync_directory") as sync:
            atomic_write(path, b"new contents")
        sync.assert_called_once_with(self.folder)
        self.assertEqual(path.read_bytes(), b"new contents")

    def test_two_file_commit_syncs_journal_before_data_and_after_removal(self):
        manager = self.open_manager()
        states = []
        def record(path):
            states.append((manager.journal_path.exists(), self.tasks_path.read_bytes(), self.settings_path.read_bytes()))
        with patch("data_manager.sync_directory", side_effect=record):
            manager.reset_all()
        self.assertEqual([state[0] for state in states], [True, True, True, False])

    def test_default_files_are_created_in_the_app_folder(self):
        other = self.folder / "other"
        other.mkdir()
        working_directory = Path.cwd()
        try:
            os.chdir(other)
            with patch("data_manager.__file__", str(self.folder / "data_manager.py")):
                manager = DataManager()
                self.addCleanup(manager.close)
            self.assertEqual(manager.tasks, [])
            self.assertTrue(self.tasks_path.is_file())
            self.assertTrue(self.settings_path.is_file())
            self.assertEqual(list(other.iterdir()), [])
        finally:
            os.chdir(working_directory)

    def test_legacy_files_and_backup_round_trip(self):
        self.write_json(self.tasks_path, {"tasks": [LEGACY_TASK], "metadata": "retain"})
        self.write_json(self.settings_path, {
            "theme": "Dark",
            "subject_colors": {"영어": "#51CF66"},
            "timetable": {"mon": [{"subject": "영어", "teacher": "김 선생님", "room": "101"}]},
            "metadata": {"legacy": True},
        })
        original = self.tasks_path.read_bytes()
        manager = self.open_manager()
        self.assertFalse(manager.issues)
        self.assertEqual(self.tasks_path.read_bytes(), original)
        task = manager.tasks[0]
        self.assertEqual((task["due_date"], task["due_time"]), ("2026-03-09", "04:05"))
        self.assertEqual(task["extra"], LEGACY_TASK["extra"])
        self.assertFalse(task["completed"])
        self.assertEqual(manager.subjects, ["영어", "생명과학"])
        self.assertEqual(manager.settings["theme"], "dark")
        self.assertEqual(manager.settings["timetable"]["mon"][0]["room"], "101")
        self.assertTrue(all(len(manager.settings["timetable"][day]) == PERIODS for day in DAYS))

        manager.update_task(task["id"], {"title": "조사 결과"})
        self.assertEqual(json.loads(self.tasks_path.read_bytes())["metadata"], "retain")
        self.assertEqual(manager.tasks[0]["checklist"][0]["extra"], "유지")

        backup = self.folder / "backup.json"
        manager.export_backup(backup)
        self.assertEqual(set(json.loads(backup.read_bytes())), {"tasks", "settings"})
        tasks, settings = manager.read_backup(backup)
        manager.reset_all()
        manager.restore_backup(tasks, settings)
        self.assertEqual(manager.tasks, tasks)
        self.assertEqual(manager.settings, settings)
        self.assertEqual(manager.settings["metadata"], {"legacy": True})

    def test_bad_tasks_are_preserved_until_explicit_replacement(self):
        original = b'{"tasks": [{"id": "broken", "checklist": null}]}'
        self.tasks_path.write_bytes(original)
        manager = self.open_manager()
        self.assertEqual(self.tasks_path.read_bytes(), original)
        self.assertFalse(manager.tasks_editable)
        self.assertTrue(manager.settings_editable)
        self.assertIn("tasks.json", manager.issues[0])
        with self.assertRaises(DataError):
            manager.add_task(LEGACY_TASK)
        manager.set_theme("light")

        manager.reset_tasks()
        self.assertTrue(manager.tasks_editable)
        self.assertEqual(manager.settings["theme"], "light")
        saved_originals = list(self.folder.glob("tasks.json.damaged-*"))
        self.assertEqual([path.read_bytes() for path in saved_originals], [original])
        self.assertEqual(json.loads(self.tasks_path.read_bytes()), {"tasks": []})

    def test_malformed_settings_are_preserved_until_backup_restore(self):
        original = b'{"theme": "dark",'
        self.settings_path.write_bytes(original)
        manager = self.open_manager()
        self.assertTrue(manager.tasks_editable)
        self.assertFalse(manager.settings_editable)
        self.assertEqual(self.settings_path.read_bytes(), original)
        with self.assertRaises(DataError):
            manager.set_theme("light")
        with self.assertRaises(DataError):
            manager.reset_timetable()
        manager.restore_backup([LEGACY_TASK], default_settings())
        self.assertFalse(manager.issues)
        self.assertEqual(len(manager.tasks), 1)
        self.assertEqual([path.read_bytes() for path in self.folder.glob("settings.json.damaged-*")], [original])

    def test_invalid_backup_leaves_both_files_intact(self):
        manager = self.open_manager()
        manager.add_task(LEGACY_TASK)
        originals = self.tasks_path.read_bytes(), self.settings_path.read_bytes()
        backup = self.folder / "bad.json"
        for payload in (
            {"tasks": [LEGACY_TASK], "settings": []},
            {"tasks": [LEGACY_TASK, LEGACY_TASK], "settings": {}},
            {"tasks": [{**LEGACY_TASK, "checklist": [None]}], "settings": {}},
            {"tasks": [LEGACY_TASK], "settings": {"timetable": {"fri": [False]}}},
        ):
            with self.subTest(payload=payload):
                self.write_json(backup, payload)
                with self.assertRaises(DataError):
                    manager.read_backup(backup)
                self.assertEqual((self.tasks_path.read_bytes(), self.settings_path.read_bytes()), originals)

    def test_mutations_do_not_change_memory_or_disk_on_write_failure(self):
        manager = self.open_manager()
        manager.add_task(LEGACY_TASK)
        task_id = LEGACY_TASK["id"]
        old_task = manager.get_task_by_id(task_id)
        original = self.tasks_path.read_bytes()
        edits = (
            lambda: manager.update_task(task_id, {"title": "수정"}),
            lambda: manager.delete_task(task_id),
            lambda: manager.set_task_completed(task_id, True),
            lambda: manager.set_checklist_done(task_id, 0, True),
        )
        with patch("data_manager.atomic_write", side_effect=PermissionError("read-only")):
            for edit in edits:
                with self.subTest(edit=edit):
                    with self.assertRaisesRegex(DataError, "저장할 수 없습니다"):
                        edit()
                    self.assertEqual(manager.get_task_by_id(task_id), old_task)
                    self.assertEqual(self.tasks_path.read_bytes(), original)
        manager.set_checklist_done(task_id, 0, True)
        self.assertTrue(manager.get_task_by_id(task_id)["checklist"][0]["done"])

    def test_restore_rolls_back_first_file_if_second_write_fails(self):
        manager = self.open_manager()
        manager.add_task(LEGACY_TASK)
        manager.set_theme("dark")
        originals = self.tasks_path.read_bytes(), self.settings_path.read_bytes()

        def fail_settings(path, contents):
            if path == self.settings_path:
                raise PermissionError("read-only")
            atomic_write(path, contents)

        with patch("data_manager.atomic_write", side_effect=fail_settings):
            with self.assertRaises(DataError):
                manager.restore_backup([], default_settings())

        self.assertEqual((self.tasks_path.read_bytes(), self.settings_path.read_bytes()), originals)
        self.assertEqual(len(manager.tasks), 1)
        self.assertEqual(manager.settings["theme"], "dark")
        self.assertFalse(manager.journal_path.exists())

    def test_restart_recovers_after_interruption_between_writes(self):
        manager = self.open_manager()
        manager.add_task(LEGACY_TASK)
        originals = self.tasks_path.read_bytes(), self.settings_path.read_bytes()

        def interrupt_on_settings(path, contents):
            if path == self.settings_path:
                raise KeyboardInterrupt
            atomic_write(path, contents)

        with patch("data_manager.atomic_write", side_effect=interrupt_on_settings):
            with self.assertRaises(KeyboardInterrupt):
                manager.reset_all()

        self.assertTrue(manager.journal_path.exists())
        self.assertNotEqual(self.tasks_path.read_bytes(), originals[0])
        manager.close()
        restarted = self.open_manager()
        self.assertFalse(restarted.journal_path.exists())
        self.assertFalse(restarted.issues)
        self.assertEqual((self.tasks_path.read_bytes(), self.settings_path.read_bytes()), originals)

    def test_failed_rollback_locks_edits_until_successful_restart(self):
        manager = self.open_manager()
        manager.add_task(LEGACY_TASK)
        original = self.tasks_path.read_bytes()

        def fail_settings_and_rollback(path, contents):
            if path == self.settings_path or (path == self.tasks_path and contents == original):
                raise PermissionError("storage unavailable")
            atomic_write(path, contents)

        with patch("data_manager.atomic_write", side_effect=fail_settings_and_rollback):
            with self.assertRaisesRegex(DataError, "되돌리지 못했습니다"):
                manager.reset_all()
            with self.assertRaises(DataError):
                manager.reset_tasks()

        self.assertTrue(manager.recovery_blocked)
        self.assertFalse(manager.tasks_editable)
        self.assertFalse(manager.settings_editable)
        self.assertTrue(manager.journal_path.exists())
        manager.close()
        restarted = self.open_manager()
        self.assertFalse(restarted.issues)
        self.assertEqual(self.tasks_path.read_bytes(), original)

    def test_scoped_reset_only_changes_intended_data(self):
        manager = self.open_manager()
        manager.add_task(LEGACY_TASK)
        manager.set_theme("dark")
        manager.set_period("fri", 6, "음악", "김 선생님")
        original_settings = self.settings_path.read_bytes()
        manager.reset_tasks()
        self.assertFalse(manager.tasks)
        self.assertEqual(self.settings_path.read_bytes(), original_settings)

        manager.add_task(LEGACY_TASK)
        original_tasks = self.tasks_path.read_bytes()
        manager.reset_timetable()
        self.assertEqual(self.tasks_path.read_bytes(), original_tasks)
        self.assertEqual(manager.settings, {**default_settings(), "theme": "dark"})

    def test_only_one_manager_can_write_to_the_same_folder(self):
        manager = self.open_manager()
        with self.assertRaisesRegex(DataError, "다른 플래너 창"):
            DataManager(self.folder)
        manager.close()
        self.open_manager()

    def test_backup_does_not_overwrite_live_files_or_lock(self):
        manager = self.open_manager()
        for path in (manager.tasks_path, manager.settings_path, manager.lock_path, manager.journal_path):
            with self.subTest(path=path):
                with self.assertRaisesRegex(DataError, "백업 대상"):
                    manager.export_backup(path)
