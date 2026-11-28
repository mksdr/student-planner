from tkinter import filedialog, messagebox

import customtkinter as ctk

from planner_data import DataError


class SettingsView(ctk.CTkFrame):
    def __init__(self, parent, controller, data_manager):
        super().__init__(parent, fg_color="transparent")
        self.controller = controller
        self.data_manager = data_manager

        ctk.CTkLabel(self, text="설정", font=ctk.CTkFont(size=24, weight="bold")).pack(
            anchor="w", padx=24, pady=(18, 8)
        )
        card = ctk.CTkScrollableFrame(self)
        card.pack(fill="both", expand=True, padx=24, pady=(0, 16))

        self.status = ctk.CTkLabel(
            card, text="", wraplength=520, justify="left", anchor="w",
            text_color=("#a61e25", "#ff8787"),
        )
        self.theme_heading = self.add_heading(card, "화면 테마")
        self.theme_option = ctk.CTkOptionMenu(
            card, values=["System", "Light", "Dark"], command=self.change_theme
        )
        self.theme_option.pack(anchor="w", padx=16, pady=(0, 16))

        self.add_heading(card, "백업 및 복구")
        ctk.CTkLabel(
            card, text="일정과 설정을 JSON 파일로 내보내거나 복구합니다.",
        ).pack(anchor="w", padx=16, pady=(0, 8))
        backup_actions = self.action_row(card)
        self.backup_btn = self.add_button(backup_actions, "JSON 내보내기", self.backup_data)
        self.restore_btn = self.add_button(backup_actions, "JSON에서 복구", self.restore_data)

        self.add_heading(card, "데이터 초기화")
        reset_actions = self.action_row(card)
        self.reset_all_btn = self.add_button(reset_actions, "전체 초기화", self.reset_all_data)
        self.reset_tasks_btn = self.add_button(reset_actions, "일정 초기화", self.reset_tasks_data)
        self.reset_timetable_btn = self.add_button(reset_actions, "시간표 초기화", self.reset_timetable_data)

        self.refresh_status()
        self.apply_theme()

    @staticmethod
    def add_heading(parent, text):
        heading = ctk.CTkLabel(parent, text=text, font=ctk.CTkFont(size=16, weight="bold"))
        heading.pack(anchor="w", padx=16, pady=(14, 6))
        return heading

    @staticmethod
    def action_row(parent):
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="x", padx=16, pady=(0, 14))
        return row

    @staticmethod
    def add_button(parent, text, command):
        button = ctk.CTkButton(parent, text=text, width=118, command=command)
        button.pack(side="left", padx=(0, 8))
        return button

    def refresh_status(self):
        issues = self.data_manager.issues
        if issues:
            if self.data_manager.recovery_blocked:
                guidance = "파일 권한을 확인한 뒤 앱을 다시 실행해 주세요."
            elif self.data_manager.settings_editable:
                guidance = "JSON 백업에서 복구하거나 일정을 초기화할 수 있습니다."
            else:
                guidance = "JSON 백업에서 복구하거나 전체 데이터를 초기화할 수 있습니다."
            self.status.configure(text="\n\n".join((*issues, guidance)))
            self.status.pack(fill="x", padx=16, pady=(10, 6), before=self.theme_heading)
        else:
            self.status.pack_forget()

        can_recover = not self.data_manager.recovery_blocked
        for button in (self.restore_btn, self.reset_all_btn, self.reset_tasks_btn):
            button.configure(state="normal" if can_recover else "disabled")
        self.backup_btn.configure(state="disabled" if issues else "normal")
        settings_state = "normal" if self.data_manager.settings_editable else "disabled"
        self.theme_option.configure(state=settings_state)
        self.reset_timetable_btn.configure(state=settings_state)

    def apply_theme(self):
        theme = self.data_manager.settings["theme"]
        self.theme_option.set(theme.capitalize())
        ctk.set_appearance_mode(theme)

    def change_theme(self, choice):
        try:
            self.data_manager.set_theme(choice.lower())
        except DataError as error:
            messagebox.showerror("테마 저장 오류", str(error), parent=self.winfo_toplevel())
        self.apply_theme()

    def backup_data(self):
        parent = self.winfo_toplevel()
        path = filedialog.asksaveasfilename(
            parent=parent, defaultextension=".json", filetypes=[("JSON", "*.json")],
            initialfile="student_planner_backup.json",
        )
        if not path:
            return
        try:
            self.data_manager.export_backup(path)
        except DataError as error:
            messagebox.showerror("백업 오류", str(error), parent=parent)
            return
        messagebox.showinfo("백업 완료", "백업 파일을 저장했습니다.", parent=parent)

    def restore_data(self):
        parent = self.winfo_toplevel()
        path = filedialog.askopenfilename(parent=parent, filetypes=[("JSON", "*.json")])
        if not path:
            return
        try:
            tasks, settings = self.data_manager.read_backup(path)
        except DataError as error:
            messagebox.showerror("복구 오류", str(error), parent=parent)
            return
        if not messagebox.askyesno(
            "백업 복구",
            f"현재 일정과 설정을 백업 내용(일정 {len(tasks)}개)으로 교체할까요?",
            parent=parent,
        ):
            return
        self.apply_data_change(
            lambda: self.data_manager.restore_backup(tasks, settings),
            "복구", "백업에서 일정과 설정을 복구했습니다.", "일정",
        )

    def confirm_reset(self, prompt, action, target):
        if messagebox.askyesno("데이터 초기화", prompt, parent=self.winfo_toplevel()):
            self.apply_data_change(action, "초기화", "선택한 데이터를 초기화했습니다.", target)

    def reset_all_data(self):
        self.confirm_reset(
            "모든 일정과 설정을 초기화할까요? 삭제된 데이터는 백업에서 복구할 수 있습니다.",
            self.data_manager.reset_all, "일정",
        )

    def reset_tasks_data(self):
        self.confirm_reset("모든 일정을 삭제할까요?", self.data_manager.reset_tasks, "일정")

    def reset_timetable_data(self):
        self.confirm_reset(
            "시간표와 과목 색상을 초기화할까요?",
            self.data_manager.reset_timetable, "시간표",
        )

    def apply_data_change(self, action, label, success, target):
        parent = self.winfo_toplevel()
        try:
            action()
        except DataError as error:
            self.refresh_status()
            messagebox.showerror(f"{label} 오류", str(error), parent=parent)
            return
        self.refresh_status()
        self.apply_theme()
        messagebox.showinfo(f"{label} 완료", success, parent=parent)
        if not self.data_manager.issues:
            self.controller.select_frame(target)
