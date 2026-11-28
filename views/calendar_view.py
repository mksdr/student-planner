from collections import defaultdict
from datetime import date

import customtkinter as ctk
from tkinter import Frame, messagebox

from planner_dates import dday_info, deadline_key, month_cells, shift_month
from views.colors import subject_text_color
from views.task_actions import TaskClicks
from views.task_editor import TaskEditor, TaskViewer


class CalendarView(ctk.CTkFrame):
    def __init__(self, parent, controller, data_manager):
        super().__init__(parent, fg_color="transparent")
        self.data_manager = data_manager
        today = date.today()
        self.current_year, self.current_month = today.year, today.month
        self.narrow = None
        self.narrow_panel = "달력"
        self.clicks = TaskClicks(self, self.open_view_dialog, self.open_edit_dialog)

        self.grid_rowconfigure(1, weight=1)
        self.setup_ui()
        self.refresh_view()
        self.update_layout(False)
        Frame.bind(self, "<Configure>", self.resize_layout, add="+")

    def setup_ui(self):
        self.panel_selector = ctk.CTkSegmentedButton(
            self, values=["달력", "마감 임박"], command=self.select_panel
        )
        self.panel_selector.set(self.narrow_panel)

        self.left_container = ctk.CTkFrame(self, fg_color="transparent")
        self.left_container.grid_columnconfigure(0, weight=1)
        self.left_container.grid_rowconfigure(1, weight=1)

        header = ctk.CTkFrame(self.left_container, fg_color="transparent")
        header.grid(row=0, column=0, pady=(4, 6), sticky="ew")
        self.btn_prev = ctk.CTkButton(header, text="◀", width=36, command=lambda: self.move_month(-1))
        self.btn_prev.pack(side="left", padx=(0, 8))
        self.lbl_month = ctk.CTkLabel(header, text="", font=ctk.CTkFont(size=19, weight="bold"))
        self.lbl_month.pack(side="left")
        self.btn_next = ctk.CTkButton(header, text="▶", width=36, command=lambda: self.move_month(1))
        self.btn_next.pack(side="left", padx=8)
        ctk.CTkButton(header, text="오늘", width=50, command=self.go_to_today).pack(side="left")
        ctk.CTkLabel(
            header, text="날짜 더블클릭으로 일정 추가", font=ctk.CTkFont(size=11),
        ).pack(side="right", padx=6)

        self.cal_body = ctk.CTkFrame(self.left_container, fg_color=("gray95", "gray15"), corner_radius=12)
        self.cal_body.grid(row=1, column=0, sticky="nsew")
        for column, name in enumerate("일월화수목금토"):
            self.cal_body.grid_columnconfigure(column, weight=1, uniform="day")
            color = "#e63946" if column == 0 else "#1c7ed6" if column == 6 else ("gray30", "gray75")
            ctk.CTkLabel(self.cal_body, text=name, text_color=color).grid(row=0, column=column, pady=1)
        for row in range(1, 7):
            self.cal_body.grid_rowconfigure(row, weight=1, uniform="week")

        self.right_container = ctk.CTkFrame(self, fg_color=("gray95", "gray15"), corner_radius=12)
        ctk.CTkLabel(
            self.right_container, text="마감 임박 요약", font=ctk.CTkFont(size=16, weight="bold")
        ).pack(anchor="w", padx=14, pady=(12, 6))
        self.dash_scroll = ctk.CTkScrollableFrame(self.right_container, fg_color="transparent", width=175)
        self.dash_scroll.pack(fill="both", expand=True, padx=6, pady=(0, 8))
        self.date_cells = []

    def resize_layout(self, event):
        if event.widget is self:
            self.update_layout(self._reverse_widget_scaling(event.width) < 850)

    def select_panel(self, selection):
        self.clicks.cancel()
        self.narrow_panel = selection
        self.show_panels()

    def update_layout(self, narrow):
        if self.narrow == narrow:
            return
        self.clicks.cancel()
        self.narrow = narrow
        self.grid_columnconfigure(0, weight=3 if not narrow else 1, minsize=0)
        self.grid_columnconfigure(1, weight=1 if not narrow else 0, minsize=205 if not narrow else 0)
        if narrow:
            self.panel_selector.grid(row=0, column=0, sticky="w", pady=(0, 4))
        else:
            self.panel_selector.grid_remove()
        self.show_panels()

    def show_panels(self):
        if not self.narrow or self.narrow_panel == "달력":
            self.left_container.grid(row=1, column=0, sticky="nsew", padx=(0, 8 if not self.narrow else 0))
        else:
            self.left_container.grid_remove()
        if not self.narrow or self.narrow_panel == "마감 임박":
            self.right_container.grid(row=1, column=0 if self.narrow else 1, sticky="nsew")
        else:
            self.right_container.grid_remove()

    def move_month(self, offset):
        self.current_year, self.current_month = shift_month(self.current_year, self.current_month, offset)
        self.refresh_view()

    def go_to_today(self):
        today = date.today()
        self.current_year, self.current_month = today.year, today.month
        self.refresh_view()

    def refresh_view(self):
        self.clicks.cancel()
        self.lbl_month.configure(text=f"{self.current_year}년 {self.current_month:02d}월")
        today = date.today()
        tasks = sorted(self.data_manager.tasks, key=deadline_key)
        by_date = defaultdict(list)
        for task in tasks:
            by_date[task["due_date"]].append(task)
        self.draw_calendar_grid(today, by_date)
        self.draw_dashboard(today, tasks)

    def draw_calendar_grid(self, today, by_date):
        for cell in self.date_cells:
            cell.destroy()
        self.date_cells.clear()
        for row, column, cell_date in month_cells(self.current_year, self.current_month):
            is_today = cell_date == today
            date_str = cell_date.isoformat()
            cell = ctk.CTkFrame(
                self.cal_body,
                width=1,
                height=1,
                fg_color=("#e7f5ff", "#1c2c40") if is_today else ("white", "gray20"),
                border_color=("#1c7ed6", "#3b5bdb") if is_today else ("gray80", "gray30"),
                border_width=2 if is_today else 1,
                corner_radius=4,
            )
            cell.grid(row=row, column=column, sticky="nsew", padx=2, pady=2)
            cell.pack_propagate(False)
            self.date_cells.append(cell)
            number = ctk.CTkLabel(
                cell, text=str(cell_date.day), height=15,
                font=ctk.CTkFont(size=11, weight="bold" if is_today else "normal"),
            )
            number.pack(anchor="nw", padx=5, pady=(2, 0))
            for widget in (cell, number):
                widget.bind("<Double-Button-1>", lambda event, day=date_str: self.open_add_dialog_with_date(day))

            tasks = by_date[date_str]
            # Reserve a line for the full day list when a fourth task exists.
            if len(tasks) > 3:
                more = ctk.CTkButton(
                    cell, text=f"+{len(tasks) - 3}개 더보기", height=15, width=1,
                    font=ctk.CTkFont(size=10), border_spacing=0,
                    fg_color=("gray90", "gray30"), text_color=("gray15", "gray90"),
                    command=lambda day=date_str: self.open_day_tasks(day),
                )
                more.pack(side="bottom", fill="x", padx=3, pady=(0, 2))
            for task in tasks[:3]:
                self.render_mini_task_tag(cell, task)

    def render_mini_task_tag(self, cell, task):
        completed = task["completed"]
        colors = self.data_manager.settings["subject_colors"]
        color = "gray50" if completed else colors.get(task["subject"], "gray50")
        tag = ctk.CTkFrame(cell, fg_color=color, height=13, corner_radius=3)
        tag.pack(fill="x", padx=4, pady=(0, 1))
        tag.pack_propagate(False)
        label = ctk.CTkLabel(
            tag, text=f"[{task['subject']}] {task['title']}",
            font=ctk.CTkFont(size=10, weight="bold", overstrike=completed),
            text_color=subject_text_color(color), anchor="w", height=13,
        )
        label.pack(fill="both", expand=True, padx=3)
        self.clicks.bind((tag, label), task["id"])

    def draw_dashboard(self, today, tasks):
        for widget in self.dash_scroll.winfo_children():
            widget.destroy()
        unfinished = [task for task in tasks if not task["completed"]]
        if not unfinished:
            ctk.CTkLabel(self.dash_scroll, text="남은 일정이 없습니다.").pack(pady=24)

        for task in unfinished:
            text, color = dday_info(task["due_date"], today)
            card = ctk.CTkFrame(self.dash_scroll, fg_color=("white", "gray20"), corner_radius=6)
            card.pack(fill="x", pady=3)
            dday = ctk.CTkLabel(card, text=text, text_color=color, width=47)
            dday.pack(side="left", padx=(4, 2), pady=4)
            title = ctk.CTkLabel(card, text=f"[{task['subject']}] {task['title']}", anchor="w")
            title.pack(side="left", fill="x", expand=True, padx=(0, 5))
            self.clicks.bind((card, dday, title), task["id"])

    def open_day_tasks(self, day):
        self.clicks.cancel()
        parent = self.winfo_toplevel()
        dialog = ctk.CTkToplevel(parent)
        dialog.title(f"{day} 일정")
        dialog.geometry("470x430")
        dialog.transient(parent)
        dialog.grab_set()
        dialog.bind("<Escape>", lambda event: dialog.destroy())

        buttons = ctk.CTkFrame(dialog, fg_color="transparent")
        buttons.pack(side="bottom", fill="x", padx=12, pady=12)
        ctk.CTkButton(buttons, text="닫기", width=80, command=dialog.destroy).pack(side="right")

        def open_from_day(action, value):
            dialog.destroy()
            action(value)

        ctk.CTkButton(
            buttons, text="일정 추가", width=100,
            state="normal" if self.data_manager.tasks_editable else "disabled",
            command=lambda: open_from_day(self.open_add_dialog_with_date, day),
        ).pack(side="left")
        content = ctk.CTkScrollableFrame(dialog)
        content.pack(fill="both", expand=True, padx=12, pady=(12, 0))
        for task in sorted(self.data_manager.tasks, key=deadline_key):
            if task["due_date"] == day:
                ctk.CTkButton(
                    content,
                    anchor="w",
                    text=f"{task['due_time']}  [{task['subject']}] {task['title']}",
                    command=lambda task_id=task["id"]: open_from_day(self.open_view_dialog, task_id),
                ).pack(fill="x", pady=3)

    def open_add_dialog_with_date(self, day):
        self.clicks.cancel()
        parent = self.winfo_toplevel()
        if not self.data_manager.tasks_editable:
            messagebox.showerror("일정 편집 불가", "설정에서 일정 데이터를 복구해 주세요.", parent=parent)
            return
        TaskEditor(parent, self.data_manager, refresh_callback=self.refresh_view, initial_date=day)

    def open_edit_dialog(self, task_id):
        if self.data_manager.tasks_editable:
            TaskEditor(self.winfo_toplevel(), self.data_manager, task_id, self.refresh_view)

    def open_view_dialog(self, task_id):
        TaskViewer(self.winfo_toplevel(), self.data_manager, task_id, self.refresh_view)

    def destroy(self):
        self.clicks.cancel()
        super().destroy()
