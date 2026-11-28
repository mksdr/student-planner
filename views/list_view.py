from datetime import date
from tkinter import messagebox

import customtkinter as ctk

from planner_data import DataError
from planner_dates import dday_info, deadline_key
from views.colors import subject_text_color
from views.task_actions import TaskClicks
from views.task_editor import TaskEditor, TaskViewer

class ListView(ctk.CTkFrame):
    def __init__(self, parent, controller, data_manager):
        super().__init__(parent, fg_color="transparent")
        self.controller = controller
        self.data_manager = data_manager

        # 현재 렌더링 필터 조건
        self.filter_status = "전체"  # 전체, 미완료, 완료
        self.filter_subject = None
        self.all_subjects_label = "전체 과목"
        self.filter_priority_only = False
        self.clicks = TaskClicks(self, self.open_task_view_dialog, self.open_task_edit_dialog)
        
        self.setup_ui()
        self.refresh_list()

    def setup_ui(self):
        # 상단 타이틀 및 일정 추가 버튼 프레임
        self.header_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.header_frame.pack(fill="x", padx=30, pady=(25, 10))

        self.title_label = ctk.CTkLabel(
            self.header_frame, 
            text="📝 수행평가 & 과제 목록", 
            font=ctk.CTkFont(family="Inter", size=24, weight="bold")
        )
        self.title_label.pack(side="left")

        # "+ 일정 추가" 버튼
        self.btn_add_task = ctk.CTkButton(
            self.header_frame,
            text="➕ 일정 추가",
            font=ctk.CTkFont(family="Inter", size=13, weight="bold"),
            fg_color="#1c7ed6",
            hover_color="#1864ab",
            width=110,
            command=self.open_task_add_dialog
        )
        self.btn_add_task.configure(state="normal" if self.data_manager.tasks_editable else "disabled")
        self.btn_add_task.pack(side="right")

        # 필터링 바 프레임
        self.filter_bar = ctk.CTkFrame(self, fg_color=("gray95", "gray15"), height=50)
        self.filter_bar.pack(fill="x", padx=30, pady=(5, 15))

        # 1. 완료 상태 필터 (전체/미완료/완료)
        self.seg_filter = ctk.CTkSegmentedButton(
            self.filter_bar,
            values=["전체", "미완료", "완료"],
            command=self.change_status_filter
        )
        self.seg_filter.set("미완료")  # 디폴트는 미완료 리스트 표시
        self.filter_status = "미완료"
        self.seg_filter.pack(side="left", padx=15, pady=10)

        # 2. 과목 필터 콤보박스
        self.combo_subject_filter = ctk.CTkComboBox(
            self.filter_bar,
            values=[self.all_subjects_label],
            state="readonly",
            width=130,
            command=self.change_subject_filter
        )
        self.combo_subject_filter.pack(side="left", padx=10, pady=10)

        # 3. 중요 일정 스위치
        self.switch_priority = ctk.CTkSwitch(
            self.filter_bar,
            text="⭐ 중요 일정만",
            font=ctk.CTkFont(size=12),
            command=self.toggle_priority_filter
        )
        self.switch_priority.pack(side="right", padx=15, pady=10)

        # 메인 일정 카드 리스트 영역 (스크롤 가능 프레임)
        self.list_container = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.list_container.pack(fill="both", expand=True, padx=30, pady=(0, 20))

    # --- 필터링 이벤트 핸들러 ---
    
    def change_status_filter(self, val):
        self.filter_status = val
        self.refresh_list()

    def change_subject_filter(self, val):
        self.filter_subject = None if val == self.all_subjects_label else val
        self.refresh_list()

    def toggle_priority_filter(self):
        self.filter_priority_only = self.switch_priority.get() == 1
        self.refresh_list()

    # --- 다이얼로그 호출 ---

    def open_task_add_dialog(self):
        self.clicks.cancel()
        if not self.data_manager.tasks_editable:
            return
        # Toplevel 윈도우 생성
        TaskEditor(self.winfo_toplevel(), self.data_manager, refresh_callback=self.refresh_list)

    def open_task_edit_dialog(self, task_id):
        self.clicks.cancel()
        if not self.data_manager.tasks_editable:
            return
        # 특정 일정 클릭 시 편집 모달 로드
        TaskEditor(self.winfo_toplevel(), self.data_manager, task_id=task_id, refresh_callback=self.refresh_list)

    def open_task_view_dialog(self, task_id):
        self.clicks.cancel()
        # 특정 일정 클릭 시 상세 조회 모달 로드
        TaskViewer(self.winfo_toplevel(), self.data_manager, task_id=task_id, refresh_callback=self.refresh_list)

    def refresh_list(self):
        self.clicks.cancel()
        subjects = self.data_manager.subjects
        self.all_subjects_label = "전체 과목"
        while self.all_subjects_label in subjects:
            self.all_subjects_label += " (필터)"
        if self.filter_subject not in subjects:
            self.filter_subject = None
        self.combo_subject_filter.configure(values=[self.all_subjects_label, *subjects])
        self.combo_subject_filter.set(self.filter_subject or self.all_subjects_label)
        self.btn_add_task.configure(state="normal" if self.data_manager.tasks_editable else "disabled")

        for widget in self.list_container.winfo_children():
            widget.destroy()

        sorted_tasks = sorted(self.data_manager.tasks, key=deadline_key)
        today = date.today()

        count = 0
        for task in sorted_tasks:
            # 1. 완료 상태 필터 적용
            is_completed = task.get("completed", False)
            if self.filter_status == "미완료" and is_completed:
                continue
            elif self.filter_status == "완료" and not is_completed:
                continue

            # 2. 과목 필터 적용
            subject_name = task.get("subject", "")
            if self.filter_subject is not None and subject_name != self.filter_subject:
                continue

            # 3. 중요도 필터 적용
            is_priority = task.get("priority", False)
            if self.filter_priority_only and not is_priority:
                continue

            count += 1
            self.render_task_card(task, today)

        # 리스트가 비어있을 때 플레이스홀더 출력
        if count == 0:
            self.no_task_lbl = ctk.CTkLabel(
                self.list_container,
                text="조건에 맞는 일정이 없습니다.",
                font=ctk.CTkFont(size=14),
                text_color="gray"
            )
            self.no_task_lbl.pack(pady=50)

    def render_task_card(self, task, today):
        # 개별 카드의 외부 테두리/바탕 프레임
        # 중요 일정일 경우 테두리에 골드 하이라이트 효과 적용
        border_color = ("#ffc01a", "#d4a317") if task.get("priority", False) else None
        border_width = 1.5 if task.get("priority", False) else 0

        card = ctk.CTkFrame(
            self.list_container,
            fg_color=("white", "gray20"),
            border_color=border_color,
            border_width=border_width,
            height=70
        )
        card.pack(fill="x", pady=6, ipady=4)

        # 1. 완료 체크박스
        chk_var = ctk.BooleanVar(value=task.get("completed", False))
        chk = ctk.CTkCheckBox(
            card,
            text="",
            variable=chk_var,
            width=24,
            state="normal" if self.data_manager.tasks_editable else "disabled",
            command=lambda t_id=task["id"], cv=chk_var: self.toggle_task_complete(t_id, cv),
        )
        chk.pack(side="left", padx=(15, 10))

        # 2. 과목 컬러 뱃지 (Badge)
        sub_colors = self.data_manager.settings.get("subject_colors", {})
        bg_col = sub_colors.get(task.get("subject", ""), "gray50")
        
        badge = ctk.CTkFrame(
            card, 
            fg_color=bg_col,
            corner_radius=6,
            height=26,
            width=65
        )
        badge.pack(side="left", padx=5)
        badge.pack_propagate(False)
        
        # 뱃지 안의 과목 텍스트
        badge_lbl = ctk.CTkLabel(
            badge, 
            text=task.get("subject", ""), 
            font=ctk.CTkFont(size=11, weight="bold"),
            text_color=subject_text_color(bg_col)
        )
        badge_lbl.pack(expand=True)

        # 3. 마감 D-day 정보 및 라벨
        dday_text, dday_color = dday_info(task["due_date"], today)
        dday_lbl = ctk.CTkLabel(
            card,
            text=dday_text,
            text_color=dday_color,
            font=ctk.CTkFont(family="Inter", size=14, weight="bold"),
            width=50
        )
        dday_lbl.pack(side="left", padx=10)

        # 4. 일정 제목 및 세부 설명 (텍스트 취소선 효과 또는 연하게 처리)
        text_color = "gray50" if task.get("completed", False) else ("black", "white")
        font_style = ctk.CTkFont(
            size=14, 
            weight="bold",
            overstrike=task.get("completed", False)  # 완료 시 가볍게 가로선 처리
        )
        
        title_lbl = ctk.CTkLabel(
            card,
            text=task.get("title", ""),
            font=font_style,
            text_color=text_color,
            anchor="w"
        )

        # 마감 시각 표기
        time_lbl = ctk.CTkLabel(
            card,
            text=f"⏰ {task.get('due_time', '23:59')}",
            font=ctk.CTkFont(size=12),
            text_color="gray50"
        )

        # 5. 선택적 진행률 바 (Sub-checklist가 있는 경우에만 렌더링)
        checklist = task.get("checklist", [])
        if checklist:
            total_items = len(checklist)
            done_items = sum(1 for item in checklist if item.get("done", False))
            progress_ratio = done_items / total_items
            percent_val = int(progress_ratio * 100)

            # 진행 바 프레임
            progress_container = ctk.CTkFrame(card, fg_color="transparent")

            pbar = ctk.CTkProgressBar(
                progress_container,
                width=80,
                height=8,
                progress_color="#2b8a3e"
            )
            pbar.set(progress_ratio)
            pbar.pack(pady=(0, 2))

            p_lbl = ctk.CTkLabel(
                progress_container,
                text=f"{percent_val}% 완료",
                font=ctk.CTkFont(size=10, weight="normal"),
                text_color="gray"
            )
            p_lbl.pack()

            btn_modify = ctk.CTkButton(
            card,
            text="✎",
            width=28,
            height=28,
            font=ctk.CTkFont(size=14),
            fg_color="transparent",
            border_width=1,
            border_color=("gray60", "gray40"),
            text_color=("gray10", "gray90"),
            hover_color=("gray85", "gray25"),
            state="normal" if self.data_manager.tasks_editable else "disabled",
            command=lambda t_id=task["id"]: self.open_task_edit_dialog(t_id)
        )
        btn_modify.pack(side="right", padx=(5, 15))

        btn_view = ctk.CTkButton(
            card,
            text="👁️ 보기",
            width=50,
            height=28,
            fg_color="transparent",
            border_width=1,
            border_color=("gray60", "gray40"),
            text_color=("gray10", "gray90"),
            hover_color=("gray85", "gray25"),
            command=lambda t_id=task.get("id"): self.open_task_view_dialog(t_id)
        )
        btn_view.pack(side="right", padx=5)
        if checklist:
            progress_container.pack(side="right", padx=8)
        time_lbl.pack(side="right", padx=8)
        title_lbl.pack(side="left", fill="x", expand=True, padx=8)
        self.clicks.bind((card, title_lbl, time_lbl, dday_lbl), task["id"])

    def toggle_task_complete(self, task_id, variable):
        try:
            self.data_manager.set_task_completed(task_id, variable.get())
        except DataError as error:
            task = self.data_manager.get_task_by_id(task_id)
            variable.set(task["completed"] if task else False)
            messagebox.showerror("완료 상태 저장 오류", str(error), parent=self.winfo_toplevel())
            return
        self.refresh_list()

    def destroy(self):
        self.clicks.cancel()
        super().destroy()
