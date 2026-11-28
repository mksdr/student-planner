import base64
import json
import math
import os
import random
from copy import deepcopy
from datetime import datetime
from pathlib import Path
from tempfile import NamedTemporaryFile
from uuid import uuid4

from filelock import FileLock, Timeout

from planner_data import (
    DAYS,
    PERIODS,
    SUBJECT_PALETTE,
    DataError,
    default_settings,
    normalize_settings,
    normalize_tasks,
    require_type,
)

TASKS_FILE = "tasks.json"
SETTINGS_FILE = "settings.json"
JOURNAL_FILE = ".student-planner-recovery.json"
LOCK_FILE = ".student-planner.lock"


def read_json(path):
    def invalid_constant(value):
        raise DataError(f"JSON에서 허용되지 않는 값입니다: {value}")

    def finite_float(value):
        number = float(value)
        return number if math.isfinite(number) else invalid_constant(value)

    try:
        return json.loads(
            path.read_text(encoding="utf-8-sig"),
            parse_constant=invalid_constant,
            parse_float=finite_float,
        )
    except RecursionError as error:
        raise DataError("JSON 구조가 너무 깊습니다.") from error


def json_bytes(payload):
    return (json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode("utf-8", errors="backslashreplace")


class DirectorySyncError(OSError):
    pass


def sync_directory(path):
    """Persist directory changes on platforms that support directory fsync."""
    if os.name == "nt":
        return
    try:
        descriptor = os.open(path, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
        try:
            os.fsync(descriptor)
        finally:
            os.close(descriptor)
    except OSError as error:
        raise DirectorySyncError(str(error)) from error


def atomic_write(path, contents):
    temporary = None
    try:
        with NamedTemporaryFile(dir=path.parent, prefix=".student-planner-", suffix=".tmp", delete=False) as stream:
            temporary = Path(stream.name)
            stream.write(contents)
            stream.flush()
            os.fsync(stream.fileno())
        temporary.replace(path)
        sync_directory(path.parent)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def read_original(path):
    try:
        return path.read_bytes()
    except FileNotFoundError:
        return None


class DataManager:
    def __init__(self, data_dir=None):
        self.data_dir = Path(data_dir).resolve() if data_dir is not None else Path(__file__).resolve().parent
        self.tasks_path = self.data_dir / TASKS_FILE
        self.settings_path = self.data_dir / SETTINGS_FILE
        self.journal_path = self.data_dir / JOURNAL_FILE
        self.lock_path = self.data_dir / LOCK_FILE
        self._lock = FileLock(self.lock_path)
        self._issues = {}
        self._recovery_error = None

        try:
            self._lock.acquire(timeout=0)
        except Timeout as error:
            raise DataError("이 폴더의 데이터를 다른 플래너 창에서 사용하고 있습니다. 기존 창을 닫고 다시 실행해 주세요.") from error
        except OSError as error:
            raise DataError(f"데이터 폴더를 잠글 수 없습니다. 폴더 권한을 확인해 주세요.\n{error}") from error

        try:
            try:
                self._recover()
            except (OSError, ValueError, DataError) as error:
                self._recovery_error = f"이전 저장을 복구하지 못했습니다. 파일 권한을 확인한 뒤 앱을 다시 실행해 주세요.\n{error}"

            self._task_payload = self._load(self.tasks_path, {"tasks": []}, self._normalize_task_payload)
            self.settings = self._load(self.settings_path, default_settings(), normalize_settings)
        except BaseException:
            self.close()
            raise

    def close(self):
        self._lock.release()

    @property
    def tasks(self):
        return self._task_payload["tasks"]

    @property
    def subjects(self):
        return list(dict.fromkeys([*self.settings["subject_colors"], *(task["subject"] for task in self.tasks)]))

    @property
    def issues(self):
        return tuple(filter(None, [self._recovery_error, *self._issues.values()]))

    @property
    def tasks_editable(self):
        return not self._recovery_error and self.tasks_path not in self._issues

    @property
    def settings_editable(self):
        return not self._recovery_error and self.settings_path not in self._issues

    @property
    def recovery_blocked(self):
        return self._recovery_error is not None

    @staticmethod
    def _normalize_task_payload(payload):
        require_type(payload, dict, "일정 파일")
        return {**payload, "tasks": normalize_tasks(payload.get("tasks"))}

    def _load(self, path, default, normalize):
        try:
            return normalize(read_json(path))
        except FileNotFoundError:
            if not self._recovery_error:
                try:
                    atomic_write(path, json_bytes(default))
                except OSError as error:
                    self._issues[path] = f"{path.name}을(를) 만들 수 없습니다.\n{error}"
        except (OSError, ValueError, DataError) as error:
            self._issues[path] = f"{path.name}을(를) 읽을 수 없습니다.\n{error}"
        return default

    def _recover(self):
        try:
            journal = read_json(self.journal_path)
        except FileNotFoundError:
            return

        paths = (self.tasks_path, self.settings_path)
        if not isinstance(journal, dict) or set(journal) != {path.name for path in paths}:
            raise DataError(f"{JOURNAL_FILE} 형식이 올바르지 않습니다.")
        originals = {}
        for path in paths:
            encoded = journal[path.name]
            if encoded is None:
                originals[path] = None
            else:
                require_type(encoded, str, f"{JOURNAL_FILE}의 {path.name}")
                originals[path] = base64.b64decode(encoded, validate=True)

        for path, contents in originals.items():
            if contents is None:
                path.unlink(missing_ok=True)
                sync_directory(path.parent)
            elif read_original(path) != contents:
                atomic_write(path, contents)
        self.journal_path.unlink()
        sync_directory(self.journal_path.parent)

    def _check_writable(self, path, replace_damaged):
        if self._recovery_error:
            raise DataError(self._recovery_error)
        if path in self._issues and not replace_damaged:
            raise DataError(f"{self._issues[path]}\n설정에서 데이터를 복구하거나 초기화해 주세요.")

    def _preserve_damaged(self, path, original):
        if path in self._issues and original is not None:
            stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
            copy_path = path.with_name(f"{path.name}.damaged-{stamp}-{uuid4().hex[:8]}")
            atomic_write(copy_path, original)

    def _commit(self, *, tasks=None, settings=None, replace_damaged=False):
        changes = {}
        if tasks is not None:
            self._check_writable(self.tasks_path, replace_damaged)
            tasks = {**self._task_payload, "tasks": normalize_tasks(tasks)}
            changes[self.tasks_path] = tasks
        if settings is not None:
            self._check_writable(self.settings_path, replace_damaged)
            settings = normalize_settings(settings)
            changes[self.settings_path] = settings

        try:
            self._write_changes({path: json_bytes(data) for path, data in changes.items()})
        except (OSError, ValueError) as error:
            if isinstance(error, DirectorySyncError):
                self._recovery_error = "저장 결과를 확인할 수 없습니다. 앱을 다시 실행해 주세요."
            raise DataError(f"데이터를 저장할 수 없습니다. 파일 권한과 저장 공간을 확인해 주세요.\n{error}") from error

        if tasks is not None:
            self._task_payload = tasks
        if settings is not None:
            self.settings = settings
        for path in changes:
            self._issues.pop(path, None)

    def _write_changes(self, changes):
        if len(changes) == 1:
            path, contents = next(iter(changes.items()))
            if path in self._issues:
                self._preserve_damaged(path, read_original(path))
            atomic_write(path, contents)
            return

        # Keep the recovery record until every replacement succeeds.
        journal = {}
        for path in changes:
            original = read_original(path)
            self._preserve_damaged(path, original)
            journal[path.name] = None if original is None else base64.b64encode(original).decode("ascii")
        atomic_write(self.journal_path, json_bytes(journal))

        try:
            for path, contents in changes.items():
                atomic_write(path, contents)
            self.journal_path.unlink()
            sync_directory(self.journal_path.parent)
        except OSError:
            try:
                self._recover()
            except (OSError, ValueError, DataError) as error:
                self._recovery_error = f"저장을 되돌리지 못했습니다. 파일 권한을 확인한 뒤 앱을 다시 실행해 주세요.\n{error}"
                raise DataError(self._recovery_error) from error
            raise

    def get_task_by_id(self, task_id):
        return next((deepcopy(task) for task in self.tasks if task["id"] == task_id), None)

    def add_task(self, task_data):
        task = {**task_data, "id": task_data.get("id", f"task_{uuid4().hex}")}
        self._commit(tasks=[*self.tasks, task])

    def update_task(self, task_id, updated_data):
        if self.get_task_by_id(task_id) is None:
            raise DataError("일정을 찾을 수 없습니다.")
        self._commit(tasks=[
            {**task, **updated_data, "id": task_id} if task["id"] == task_id else task
            for task in self.tasks
        ])

    def delete_task(self, task_id):
        if self.get_task_by_id(task_id) is None:
            raise DataError("일정을 찾을 수 없습니다.")
        self._commit(tasks=[task for task in self.tasks if task["id"] != task_id])

    def set_task_completed(self, task_id, completed):
        self.update_task(task_id, {"completed": completed})

    def set_checklist_done(self, task_id, index, done):
        task = self.get_task_by_id(task_id)
        if task is None or not 0 <= index < len(task["checklist"]):
            raise DataError("체크리스트 항목을 찾을 수 없습니다.")
        task["checklist"][index]["done"] = done
        self.update_task(task_id, {"checklist": task["checklist"]})

    def set_theme(self, theme):
        self._commit(settings={**self.settings, "theme": theme})

    def set_period(self, day, index, subject, teacher):
        self._check_writable(self.settings_path, replace_damaged=False)
        if day not in DAYS or not 0 <= index < PERIODS:
            raise DataError("올바른 시간표 교시를 선택해 주세요.")
        settings = deepcopy(self.settings)
        cell = settings["timetable"][day][index]
        cell.update(subject=subject, teacher=teacher)
        if subject and subject not in settings["subject_colors"]:
            settings["subject_colors"][subject] = random.choice(SUBJECT_PALETTE)
        self._commit(settings=settings)

    def export_backup(self, path):
        if self.issues:
            raise DataError("복구가 필요한 데이터가 있습니다. 설정에서 문제를 해결한 뒤 백업해 주세요.")
        path = Path(path)
        try:
            for reserved in (self.tasks_path, self.settings_path, self.lock_path, self.journal_path):
                if path.resolve() == reserved.resolve() or (
                    path.exists() and reserved.exists() and path.samefile(reserved)
                ):
                    raise DataError("플래너의 데이터 파일을 백업 대상으로 선택할 수 없습니다.")
            atomic_write(path, json_bytes({"tasks": self.tasks, "settings": self.settings}))
        except (OSError, ValueError) as error:
            raise DataError(f"백업 파일을 저장할 수 없습니다.\n{error}") from error

    @staticmethod
    def read_backup(path):
        try:
            backup = require_type(read_json(Path(path)), dict, "백업 파일")
            return normalize_tasks(backup.get("tasks")), normalize_settings(backup.get("settings"))
        except (OSError, ValueError, DataError) as error:
            raise DataError(f"백업 파일을 불러올 수 없습니다.\n{error}") from error

    def restore_backup(self, tasks, settings):
        # Validate both parts again in case the caller did not use read_backup.
        require_type(tasks, list, "일정 목록")
        require_type(settings, dict, "설정")
        self._commit(tasks=tasks, settings=settings, replace_damaged=True)

    def reset_all(self):
        self._commit(tasks=[], settings=default_settings(), replace_damaged=True)

    def reset_tasks(self):
        self._commit(tasks=[], replace_damaged=True)

    def reset_timetable(self):
        defaults = default_settings()
        self._commit(settings={
            **self.settings,
            "timetable": defaults["timetable"],
            "subject_colors": defaults["subject_colors"],
        })
