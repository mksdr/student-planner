from tkinter import Tk, messagebox

import customtkinter as ctk

from data_manager import DataManager
from planner_data import DataError
from views import CalendarView, ListView, SettingsView, TimetableView

VIEWS = {"일정": CalendarView, "목록": ListView, "시간표": TimetableView, "설정": SettingsView}


class App(ctk.CTk):
    def __init__(self, data_dir=None):
        self.data_manager = DataManager(data_dir)
        try:
            super().__init__()
        except BaseException:
            self.data_manager.close()
            raise
        self.withdraw()
        try:
            ctk.set_appearance_mode(self.data_manager.settings["theme"])
            self.setup_ui()
        except BaseException:
            self.destroy()
            raise
        self.deiconify()

    def setup_ui(self):
        self.title("학생 플래너")
        self.geometry("1100x750")
        self.minsize(900, 600)
        self.grid_columnconfigure(1, weight=1, minsize=1)
        self.grid_rowconfigure(0, weight=1)

        navigation = ctk.CTkFrame(self, corner_radius=0, width=165)
        navigation.grid(row=0, column=0, sticky="nsew")
        navigation.grid_propagate(False)
        navigation.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(
            navigation, text="학생 플래너", font=ctk.CTkFont(size=20, weight="bold")
        ).grid(row=0, column=0, padx=12, pady=(24, 20))

        self.nav_buttons = {}
        for row, name in enumerate(VIEWS, 1):
            button = ctk.CTkButton(
                navigation, text=name, corner_radius=8, height=40,
                fg_color="transparent", text_color=("gray10", "gray90"),
                hover_color=("gray70", "gray30"), anchor="w", border_spacing=10,
                command=lambda selected=name: self.select_frame(selected),
            )
            button.grid(row=row, column=0, padx=12, pady=4, sticky="ew")
            self.nav_buttons[name] = button

        self.current_frame = None
        self.current_name = None
        self.select_frame("설정" if self.data_manager.issues else "일정")

    def select_frame(self, name):
        if name == self.current_name:
            return
        for button_name, button in self.nav_buttons.items():
            button.configure(fg_color=("gray75", "gray25") if button_name == name else "transparent")
        if self.current_frame is not None:
            self.current_frame.destroy()
        self.current_name = name
        self.current_frame = VIEWS[name](self, self, self.data_manager)
        self.current_frame.grid(row=0, column=1, sticky="nsew", padx=10, pady=10)

    def destroy(self):
        try:
            super().destroy()
        finally:
            self.data_manager.close()


def main():
    try:
        app = App()
    except DataError as error:
        dialog_root = Tk()
        dialog_root.withdraw()
        try:
            messagebox.showerror("학생 플래너 실행 오류", str(error), parent=dialog_root)
        finally:
            dialog_root.destroy()
        return
    app.mainloop()


if __name__ == "__main__":
    main()
