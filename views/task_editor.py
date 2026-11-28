from datetime import date
from tkinter import messagebox

import customtkinter as ctk

from planner_data import DEFAULT_COLORS, DataError
from planner_dates import month_cells, parse_date, parse_time, shift_month
from views.colors import subject_text_color

def fit_task_dialog(dialog, parent, width, preferred_height):
    parent_height = int(parent._reverse_window_scaling(parent.winfo_height()))
    screen_height = int(dialog._reverse_window_scaling(dialog.winfo_screenheight()))
    height = min(preferred_height, parent_height, screen_height - 80)
    dialog.geometry(f"{width}x{height}")


class DatePickerDialog(ctk.CTkToplevel):
    def __init__(self, parent, initial_date_str, callback):
        super().__init__(parent)
        self.callback = callback
        self.title("날짜 선택")
        self.geometry("350x400")
        
        self.transient(parent)
        self.previous_grab = self.grab_current()
        self.grab_set()
        self.protocol("WM_DELETE_WINDOW", self.destroy)

        # 초기 날짜 설정 파싱
        try:
            init_d = parse_date(initial_date_str)
        except ValueError:
            init_d = date.today()
        
        self.year = init_d.year
        self.month = init_d.month

        self.setup_ui()
        self.draw_calendar()
        self.bind("<Escape>", lambda event: self.destroy())

    def setup_ui(self):
        # 년/월 네비게이션 헤더
        self.header = ctk.CTkFrame(self, fg_color="transparent")
        self.header.pack(fill="x", padx=15, pady=15)

        self.btn_prev = ctk.CTkButton(
            self.header, text="◀", width=35, height=30,
            fg_color=("gray85", "gray25"), text_color=("black", "white"),
            hover_color=("gray75", "gray35"), command=self.prev_month
        )
        self.btn_prev.pack(side="left")

        self.lbl_month = ctk.CTkLabel(
            self.header, text="",
            font=ctk.CTkFont(family="Inter", size=15, weight="bold")
        )
        self.lbl_month.pack(side="left", fill="x", expand=True)

        self.btn_next = ctk.CTkButton(
            self.header, text="▶", width=35, height=30,
            fg_color=("gray85", "gray25"), text_color=("black", "white"),
            hover_color=("gray75", "gray35"), command=self.next_month
        )
        self.btn_next.pack(side="right")

        # 달력 그리드 영역
        self.grid_frame = ctk.CTkFrame(self, fg_color=("gray95", "gray15"), corner_radius=8)
        self.grid_frame.pack(fill="both", expand=True, padx=15, pady=(0, 15))

    def prev_month(self):
        self.year, self.month = shift_month(self.year, self.month, -1)
        self.draw_calendar()

    def next_month(self):
        self.year, self.month = shift_month(self.year, self.month, 1)
        self.draw_calendar()

    def draw_calendar(self):
        self.lbl_month.configure(text=f"{self.year}년 {self.month:02d}월")

        # 이전 위젯 소멸
        for w in self.grid_frame.winfo_children():
            w.destroy()

        # 7열 7행 격자 매핑
        for col in range(7):
            self.grid_frame.grid_columnconfigure(col, weight=1, uniform="equal")
        for row in range(7):
            self.grid_frame.grid_rowconfigure(row, weight=1, uniform="equal")

        # 1. 요일 이름 그리기
        day_names = ["일", "월", "화", "수", "목", "금", "토"]
        day_colors = ["#e63946", "gray50", "gray50", "gray50", "gray50", "gray50", "#1c7ed6"]
        for col, (day, col_color) in enumerate(zip(day_names, day_colors)):
            lbl = ctk.CTkLabel(
                self.grid_frame, text=day, text_color=col_color, 
                font=ctk.CTkFont(size=11, weight="bold")
            )
            lbl.grid(row=0, column=col, sticky="nsew", pady=2)

        for row, column, day in month_cells(self.year, self.month):
            color = ("gray10", "gray90")
            if column == 0:
                color = ("#e63946", "#ff6b6b")
            elif column == 6:
                color = ("#1c7ed6", "#4dadf7")
            ctk.CTkButton(
                self.grid_frame, text=str(day.day), width=1,
                fg_color=("white", "gray22"), text_color=color,
                hover_color=("gray85", "gray30"), corner_radius=4,
                font=ctk.CTkFont(size=11, weight="bold"),
                command=lambda selected=day: self.select_date(selected.isoformat()),
            ).grid(row=row, column=column, sticky="nsew", padx=1, pady=1)

    def select_date(self, selected_date_str):
        self.callback(selected_date_str)
        self.destroy()

    def destroy(self):
        previous_grab = self.previous_grab
        super().destroy()
        if previous_grab is not None and previous_grab.winfo_viewable():
            previous_grab.grab_set()


class TaskEditor(ctk.CTkToplevel):
    def __init__(self, parent, data_manager, task_id=None, refresh_callback=None, initial_date=None):
        super().__init__(parent)
        self.parent = parent
        self.data_manager = data_manager
        self.task_id = task_id
        self.refresh_callback = refresh_callback
        self.initial_date = initial_date or date.today().isoformat()

        # 1. 모달 팝업 창 정보 설정
        self.title("수행평가/과제 추가 및 편집" if not task_id else "수행평가/과제 상세 및 편집")
        fit_task_dialog(self, parent, 550, 700)
        self.minsize(460, 360)
        self.transient(parent)
        self.grab_set()

        # 기존 일정 데이터 로드
        self.task_data = None
        self.checklist_items = []
        if task_id is not None:
            self.task_data = self.data_manager.get_task_by_id(task_id)
            if self.task_data is None:
                self.destroy()
                messagebox.showerror("일정 편집 오류", "일정을 찾을 수 없습니다.", parent=parent)
                return
        self.setup_ui()
        if self.task_data:
            self.load_task_data()
        self.bind("<Escape>", lambda event: self.destroy())

    def setup_ui(self):
        self.setup_footer()
        # 메인 스크롤 패널
        self.scroll_frame = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.scroll_frame.pack(fill="both", expand=True, padx=20, pady=20)

        # ① 과목 선택 (드롭다운)
        self.lbl_subject = ctk.CTkLabel(
            self.scroll_frame, 
            text="과목명", 
            font=ctk.CTkFont(size=14, weight="bold")
        )
        self.lbl_subject.pack(anchor="w", pady=(5, 5))
        
        subjects = self.data_manager.subjects or list(DEFAULT_COLORS)
        self.combo_subject = ctk.CTkComboBox(self.scroll_frame, values=subjects)
        self.combo_subject.pack(fill="x", pady=(0, 15))

        # ② 일정 제목
        self.lbl_title = ctk.CTkLabel(
            self.scroll_frame, 
            text="일정 및 과제 제목", 
            font=ctk.CTkFont(size=14, weight="bold")
        )
        self.lbl_title.pack(anchor="w", pady=(5, 5))
        self.ent_title = ctk.CTkEntry(
            self.scroll_frame, 
            placeholder_text="예: 물리 실험 기획서 작성"
        )
        self.ent_title.pack(fill="x", pady=(0, 15))

        # ③ 마감 일시 선택기 (가로 병렬 및 시각화 전형 교체)
        time_container = ctk.CTkFrame(self.scroll_frame, fg_color="transparent")
        time_container.pack(fill="x", pady=(0, 15))
        time_container.grid_columnconfigure(0, weight=1)
        time_container.grid_columnconfigure(1, weight=1)

        # 마감 날짜 선택기
        self.lbl_date = ctk.CTkLabel(
            time_container, 
            text="마감 날짜", 
            font=ctk.CTkFont(size=13, weight="bold")
        )
        self.lbl_date.grid(row=0, column=0, sticky="w", pady=(0, 5))
        
        self.date_select_frame = ctk.CTkFrame(time_container, fg_color="transparent")
        self.date_select_frame.grid(row=1, column=0, sticky="ew", padx=(0, 10))
        
        self.ent_date = ctk.CTkEntry(self.date_select_frame, placeholder_text="YYYY-MM-DD")
        self.ent_date.pack(side="left", fill="x", expand=True, padx=(0, 5))
        self.ent_date.insert(0, self.initial_date)
        
        self.btn_pick_date = ctk.CTkButton(
            self.date_select_frame, 
            text="📅", 
            width=32, 
            fg_color=("gray85", "gray25"), 
            text_color=("black", "white"),
            hover_color=("gray75", "gray35"),
            command=self.open_date_picker
        )
        self.btn_pick_date.pack(side="right")

        # 마감 시간 선택기 (콤보박스 2중 결합)
        self.lbl_time = ctk.CTkLabel(
            time_container, 
            text="마감 시간", 
            font=ctk.CTkFont(size=13, weight="bold")
        )
        self.lbl_time.grid(row=0, column=1, sticky="w", pady=(0, 5))
        
        self.time_select_frame = ctk.CTkFrame(time_container, fg_color="transparent")
        self.time_select_frame.grid(row=1, column=1, sticky="ew", padx=(10, 0))
        
        hours = [f"{i:02d}" for i in range(24)]
        self.combo_hour = ctk.CTkComboBox(self.time_select_frame, values=hours, width=65)
        self.combo_hour.pack(side="left", padx=(0, 5))
        self.combo_hour.set("23") # 기본값
        
        self.lbl_colon = ctk.CTkLabel(self.time_select_frame, text=":", font=ctk.CTkFont(size=14, weight="bold"))
        self.lbl_colon.pack(side="left", padx=2)
        
        minutes = [f"{i:02d}" for i in range(60)]
        self.combo_minute = ctk.CTkComboBox(self.time_select_frame, values=minutes, width=65)
        self.combo_minute.pack(side="left", padx=(5, 0))
        self.combo_minute.set("59") # 기본값

        # ④ 중요도 설정
        self.var_priority = ctk.BooleanVar(value=False)
        self.chk_priority = ctk.CTkCheckBox(
            self.scroll_frame, 
            text="⭐ 중요 일정으로 지정 (D-day 및 목록에서 하이라이트)", 
            variable=self.var_priority,
            font=ctk.CTkFont(size=13)
        )
        self.chk_priority.pack(anchor="w", pady=(5, 20))

        # ⑤ 상세 내용 텍스트 영역
        self.lbl_desc = ctk.CTkLabel(
            self.scroll_frame, 
            text="상세 내용 설명", 
            font=ctk.CTkFont(size=14, weight="bold")
        )
        self.lbl_desc.pack(anchor="w", pady=(5, 5))
        self.txt_desc = ctk.CTkTextbox(self.scroll_frame, height=140)
        self.txt_desc.pack(fill="x", pady=(0, 20))

        # ⑥ 하위 체크리스트 영역
        self.lbl_checklist = ctk.CTkLabel(
            self.scroll_frame, 
            text="하위 체크리스트 (선택사항 - 존재할 시 진행률 표시)", 
            font=ctk.CTkFont(size=14, weight="bold")
        )
        self.lbl_checklist.pack(anchor="w", pady=(5, 5))

        chk_input_frame = ctk.CTkFrame(self.scroll_frame, fg_color="transparent")
        chk_input_frame.pack(fill="x", pady=(0, 10))
        
        self.ent_chk_item = ctk.CTkEntry(
            chk_input_frame, 
            placeholder_text="하위 작업 추가 (예: 자료 조사)"
        )
        self.ent_chk_item.pack(side="left", fill="x", expand=True, padx=(0, 10))
        self.ent_chk_item.bind("<Return>", lambda event: self.add_checklist_item())
        
        self.btn_chk_add = ctk.CTkButton(
            chk_input_frame, 
            text="추가", 
            width=60, 
            command=self.add_checklist_item
        )
        self.btn_chk_add.pack(side="right")

        self.checklist_area = ctk.CTkFrame(self.scroll_frame, fg_color="transparent")
        self.checklist_area.pack(fill="x", pady=(0, 20))

    def setup_footer(self):
        footer = ctk.CTkFrame(self, fg_color="transparent")
        footer.pack(fill="x", side="bottom", padx=20, pady=(0, 12))
        self.feedback = ctk.StringVar(value="")
        ctk.CTkLabel(
            footer, textvariable=self.feedback, text_color=("#a61e25", "#ff8787"),
            anchor="w", justify="left", wraplength=410,
        ).pack(fill="x")
        self.btn_frame = ctk.CTkFrame(footer, fg_color="transparent")
        self.btn_frame.pack(fill="x")

        self.btn_save = ctk.CTkButton(
            self.btn_frame, 
            text="저장", 
            fg_color="#2b8a3e", 
            hover_color="#237032", 
            width=100, 
            command=self.save_task
        )
        self.btn_save.pack(side="right", padx=(10, 0))

        self.btn_cancel = ctk.CTkButton(
            self.btn_frame, 
            text="취소", 
            fg_color="gray", 
            hover_color="#555555", 
            width=80, 
            command=self.destroy
        )
        self.btn_cancel.pack(side="right")

        if self.task_id:
            self.btn_delete = ctk.CTkButton(
                self.btn_frame, 
                text="삭제", 
                fg_color="#c92a2a", 
                hover_color="#a61e1e", 
                width=80, 
                command=self.delete_task
            )
            self.btn_delete.pack(side="left")

    def open_date_picker(self):
        """날짜 픽커 다이얼로그 창을 띄웁니다."""
        DatePickerDialog(self, self.ent_date.get().strip(), self.set_selected_date)

    def set_selected_date(self, date_str):
        """캘린더 다이얼로그로부터 콜백되어 날짜를 필드에 채워넣습니다."""
        self.ent_date.delete(0, "end")
        self.ent_date.insert(0, date_str)

    def load_task_data(self):
        t = self.task_data
        self.combo_subject.set(t.get("subject", ""))
        
        self.ent_title.delete(0, "end")
        self.ent_title.insert(0, t.get("title", ""))
        
        self.ent_date.delete(0, "end")
        self.ent_date.insert(0, t.get("due_date", ""))
        
        hour, minute = t["due_time"].split(":")
        self.combo_hour.set(hour)
        self.combo_minute.set(minute)
        
        self.var_priority.set(t.get("priority", False))
        self.txt_desc.insert("1.0", t.get("description", ""))

        self.checklist_items = t["checklist"]
        self.render_checklist()

    def add_checklist_item(self):
        text = self.ent_chk_item.get().strip()
        if text:
            self.checklist_items.append({"item": text, "done": False})
            self.ent_chk_item.delete(0, "end")
            self.render_checklist()

    def remove_checklist_item(self, idx):
        self.checklist_items.pop(idx)
        self.render_checklist()

    def toggle_checklist_item(self, idx, is_done):
        self.checklist_items[idx]["done"] = is_done
        self.render_checklist()

    def render_checklist(self):
        for widget in self.checklist_area.winfo_children():
            widget.destroy()

        for i, item in enumerate(self.checklist_items):
            item_card = ctk.CTkFrame(self.checklist_area, fg_color=("gray95", "gray15"), height=36)
            item_card.pack(fill="x", pady=3)
            
            chk_var = ctk.BooleanVar(value=item.get("done", False))
            chk = ctk.CTkCheckBox(
                item_card, 
                text=item['item'], 
                variable=chk_var,
                font=ctk.CTkFont(size=12, overstrike=item.get("done", False)),
                command=lambda index=i, cv=chk_var: self.toggle_checklist_item(index, cv.get())
            )
            chk.pack(side="left", padx=12, fill="x", expand=True)

            btn_del = ctk.CTkButton(
                item_card, 
                text="✕", 
                width=24, 
                height=24,
                fg_color="transparent",
                hover_color=("gray85", "gray25"),
                text_color="gray50",
                command=lambda index=i: self.remove_checklist_item(index)
            )
            btn_del.pack(side="right", padx=8)

    def show_validation_error(self, widget, message):
        self.feedback.set(message)
        widget.configure(border_color="#e03131")
        self.scroll_frame._parent_canvas.yview_moveto(0)
        widget.focus_set()

    def save_task(self):
        self.feedback.set("")
        theme = ctk.ThemeManager.theme
        for widget in (self.combo_subject, self.ent_title, self.ent_date, self.combo_hour, self.combo_minute):
            widget_style = "CTkComboBox" if isinstance(widget, ctk.CTkComboBox) else "CTkEntry"
            widget.configure(border_color=theme[widget_style]["border_color"])

        subject = self.combo_subject.get().strip()
        title = self.ent_title.get().strip()
        if not subject:
            self.show_validation_error(self.combo_subject, "과목을 선택하거나 입력해 주세요.")
            return
        if not title:
            self.show_validation_error(self.ent_title, "일정 제목을 입력해 주세요.")
            return
        try:
            due_date = parse_date(self.ent_date.get().strip()).isoformat()
        except ValueError:
            self.show_validation_error(self.ent_date, "마감 날짜를 YYYY-MM-DD 형식으로 입력해 주세요.")
            return

        hour = self.combo_hour.get().strip()
        minute = self.combo_minute.get().strip()
        try:
            parse_time(f"{hour}:00")
        except ValueError:
            self.show_validation_error(self.combo_hour, "마감 시를 0~23 사이의 숫자로 입력해 주세요.")
            return
        try:
            due_time = parse_time(f"{hour}:{minute}").isoformat(timespec="minutes")
        except ValueError:
            self.show_validation_error(self.combo_minute, "마감 분을 0~59 사이의 숫자로 입력해 주세요.")
            return

        changes = {
            "subject": subject,
            "title": title,
            "due_date": due_date,
            "due_time": due_time,
            "priority": self.var_priority.get(),
            "description": self.txt_desc.get("1.0", "end-1c").strip(),
            "checklist": self.checklist_items,
        }
        try:
            if self.task_id is None:
                self.data_manager.add_task(changes)
            else:
                self.data_manager.update_task(self.task_id, changes)
        except DataError as error:
            messagebox.showerror("일정 저장 오류", str(error), parent=self)
            return
        self.finish()

    def delete_task(self):
        if not messagebox.askyesno("일정 삭제", "이 일정을 삭제하시겠습니까?", parent=self):
            return
        try:
            self.data_manager.delete_task(self.task_id)
        except DataError as error:
            messagebox.showerror("일정 삭제 오류", str(error), parent=self)
            return
        self.finish()

    def finish(self):
        self.destroy()
        if self.refresh_callback:
            self.refresh_callback()


class TaskViewer(ctk.CTkToplevel):
    def __init__(self, parent, data_manager, task_id, refresh_callback=None):
        super().__init__(parent)
        self.parent = parent
        self.data_manager = data_manager
        self.task_id = task_id
        self.refresh_callback = refresh_callback

        self.title("수행평가/과제 상세 조회")
        fit_task_dialog(self, parent, 520, 650)
        self.minsize(420, 330)
        self.transient(parent)
        self.grab_set()

        self.task_data = self.data_manager.get_task_by_id(task_id)
        if self.task_data is None:
            self.destroy()
            messagebox.showerror("일정 보기 오류", "일정을 찾을 수 없습니다.", parent=parent)
            return
        self.checklist_items = self.task_data["checklist"]
        self.setup_ui()
        self.load_task_data()
        self.bind("<Escape>", lambda event: self.destroy())

    def setup_ui(self):
        self.setup_footer()
        # 메인 스크롤 영역
        self.scroll_frame = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.scroll_frame.pack(fill="both", expand=True, padx=20, pady=20)

        # ① 과목 뱃지 영역
        self.lbl_subject_title = ctk.CTkLabel(
            self.scroll_frame, text="과목명", font=ctk.CTkFont(size=14, weight="bold")
        )
        self.lbl_subject_title.pack(anchor="w", pady=(5, 2))
        
        self.badge_frame = ctk.CTkFrame(self.scroll_frame, height=32, corner_radius=6)
        self.badge_frame.pack(anchor="w", pady=(0, 15))
        
        self.lbl_subject = ctk.CTkLabel(
            self.badge_frame, text="", font=ctk.CTkFont(size=13, weight="bold"), text_color="white"
        )
        self.lbl_subject.pack(padx=15, pady=4)

        # ② 일정 제목
        self.lbl_title_title = ctk.CTkLabel(
            self.scroll_frame, text="일정 및 과제 제목", font=ctk.CTkFont(size=14, weight="bold")
        )
        self.lbl_title_title.pack(anchor="w", pady=(5, 2))
        
        self.lbl_title = ctk.CTkLabel(
            self.scroll_frame, text="", font=ctk.CTkFont(size=16, weight="bold"),
            anchor="w", justify="left"
        )
        self.lbl_title.pack(fill="x", pady=(0, 15))

        # ③ 마감 일시 정보
        self.lbl_due_title = ctk.CTkLabel(
            self.scroll_frame, text="마감 기한 및 시간", font=ctk.CTkFont(size=14, weight="bold")
        )
        self.lbl_due_title.pack(anchor="w", pady=(5, 2))
        
        self.lbl_due = ctk.CTkLabel(
            self.scroll_frame, text="", font=ctk.CTkFont(size=14, weight="normal"),
            anchor="w"
        )
        self.lbl_due.pack(fill="x", pady=(0, 15))

        # ④ 중요도 설정 여부
        self.chk_priority = ctk.CTkCheckBox(
            self.scroll_frame, 
            text="⭐ 중요 일정으로 지정됨", 
            state="disabled",
            font=ctk.CTkFont(size=13)
        )
        self.chk_priority.pack(anchor="w", pady=(5, 20))

        # ⑤ 상세 설명
        self.lbl_desc_title = ctk.CTkLabel(
            self.scroll_frame, text="상세 설명 내용", font=ctk.CTkFont(size=14, weight="bold")
        )
        self.lbl_desc_title.pack(anchor="w", pady=(5, 2))
        
        self.txt_desc = ctk.CTkTextbox(self.scroll_frame, height=140)
        self.txt_desc.pack(fill="x", pady=(0, 20))

        # ⑥ 하위 체크리스트 영역 (읽기 모드로 제공하되, 체크 토글은 지원)
        self.lbl_checklist_title = ctk.CTkLabel(
            self.scroll_frame, text="하위 체크리스트 진행 현황", font=ctk.CTkFont(size=14, weight="bold")
        )
        self.lbl_checklist_title.pack(anchor="w", pady=(5, 2))

        self.checklist_area = ctk.CTkFrame(self.scroll_frame, fg_color="transparent")
        self.checklist_area.pack(fill="x", pady=(0, 20))

    def setup_footer(self):
        self.btn_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.btn_frame.pack(side="bottom", fill="x", padx=20, pady=(0, 12))

        self.btn_close = ctk.CTkButton(
            self.btn_frame, 
            text="닫기", 
            fg_color="gray", 
            hover_color="#555555", 
            height=36,
            command=self.destroy
        )
        self.btn_close.pack(side="right")
        self.btn_edit = ctk.CTkButton(
            self.btn_frame, text="편집", height=36, command=self.open_editor,
            state="normal" if self.data_manager.tasks_editable else "disabled",
        )
        self.btn_edit.pack(side="right", padx=(0, 8))

    def open_editor(self):
        self.destroy()
        TaskEditor(self.parent, self.data_manager, self.task_id, self.refresh_callback)

    def load_task_data(self):
        t = self.task_data
        
        sub_name = t.get("subject", "")
        sub_colors = self.data_manager.settings.get("subject_colors", {})
        bg_col = sub_colors.get(sub_name, "gray50")
        self.badge_frame.configure(fg_color=bg_col)
        self.lbl_subject.configure(text=sub_name, text_color=subject_text_color(bg_col))
        
        self.lbl_title.configure(text=t.get("title", ""))
        
        due_date = t.get("due_date", "")
        due_time = t.get("due_time", "")
        self.lbl_due.configure(text=f"📅  {due_date}   ⏰  {due_time}")
        
        if t.get("priority", False):
            self.chk_priority.select()
        else:
            self.chk_priority.deselect()
            
        self.txt_desc.insert("1.0", t.get("description", ""))
        self.txt_desc.configure(state="disabled")

        self.render_checklist()

    def toggle_checklist_item(self, idx, variable):
        try:
            self.data_manager.set_checklist_done(self.task_id, idx, variable.get())
        except DataError as error:
            variable.set(self.checklist_items[idx]["done"])
            messagebox.showerror("체크리스트 저장 오류", str(error), parent=self)
            return
        self.checklist_items[idx]["done"] = variable.get()
        self.render_checklist()
        if self.refresh_callback:
            self.refresh_callback()

    def render_checklist(self):
        for widget in self.checklist_area.winfo_children():
            widget.destroy()

        if not self.checklist_items:
            lbl_none = ctk.CTkLabel(
                self.checklist_area, 
                text="등록된 하위 체크리스트가 없습니다.", 
                text_color="gray50", 
                font=ctk.CTkFont(size=12, slant="italic")
            )
            lbl_none.pack(anchor="w", pady=5)
            return

        for i, item in enumerate(self.checklist_items):
            item_card = ctk.CTkFrame(self.checklist_area, fg_color=("gray95", "gray15"), height=36)
            item_card.pack(fill="x", pady=3)
            
            chk_var = ctk.BooleanVar(value=item.get("done", False))
            chk = ctk.CTkCheckBox(
                item_card, 
                text=item['item'], 
                variable=chk_var,
                font=ctk.CTkFont(size=12, overstrike=item.get("done", False)),
                state="normal" if self.data_manager.tasks_editable else "disabled",
                command=lambda index=i, cv=chk_var: self.toggle_checklist_item(index, cv)
            )
            chk.pack(side="left", padx=12, fill="x", expand=True)
