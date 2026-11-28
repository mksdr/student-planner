class TaskClicks:
    """Use Tk's double-click event and defer the competing single-click action."""

    def __init__(self, owner, open_view, open_editor):
        self.owner = owner
        self.open_view = open_view
        self.open_editor = open_editor
        self.timer = None
        self.task_id = None

    def bind(self, widgets, task_id):
        for widget in widgets:
            widget.bind("<Button-1>", lambda event: self.single_click(task_id))
            widget.bind("<Double-Button-1>", lambda event: self.double_click(task_id))

    def single_click(self, task_id):
        self.cancel()
        self.task_id = task_id
        self.timer = self.owner.after(500, self._show_pending)
        return "break"

    def double_click(self, task_id):
        if self.task_id == task_id:
            self.cancel()
            self.open_editor(task_id)
        elif self.timer is not None:
            self.single_click(task_id)
        return "break"

    def _show_pending(self):
        task_id = self.task_id
        self.timer = self.task_id = None
        self.open_view(task_id)

    def cancel(self):
        if self.timer is not None:
            self.owner.after_cancel(self.timer)
            self.timer = self.task_id = None
