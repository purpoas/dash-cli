"""Interactive todo widget with add/delete/toggle and persistence."""

import json
import os

from textual import on
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Vertical
from textual.screen import ModalScreen
from textual.widget import Widget
from textual.widgets import Input, Label, Static


class TodoInputScreen(ModalScreen[str]):
    """Modal dialog prompting for a new todo's text."""

    CSS = """
    TodoInputScreen {
        align: center middle;
        background: $surface 70%;
    }
    #todo-input-dialog {
        width: 60;
        height: auto;
        border: round $accent;
        background: $panel;
        padding: 1 2;
    }
    #todo-input-label {
        margin-bottom: 1;
        text-style: bold;
        color: $accent;
    }
    """

    BINDINGS = [("escape", "cancel", "Cancel")]

    def compose(self) -> ComposeResult:
        with Vertical(id="todo-input-dialog"):
            yield Label("Add a todo", id="todo-input-label")
            yield Input(placeholder="What needs doing?", id="todo-input")

    def on_mount(self) -> None:
        self.query_one("#todo-input", Input).focus()

    @on(Input.Submitted, "#todo-input")
    def _submitted(self, event: Input.Submitted) -> None:
        self.dismiss(event.value.strip())

    def action_cancel(self) -> None:
        self.dismiss(None)


class TodoWidget(Widget):
    """Interactive todo list: add, delete, toggle, navigate, persist."""

    can_focus = True

    BINDINGS = [
        Binding("a", "add", "Add"),
        Binding("d", "delete", "Delete"),
        Binding("up,k", "cursor_up", "Up", show=False),
        Binding("down,j", "cursor_down", "Down", show=False),
        Binding("enter,space,x", "toggle", "Toggle"),
    ]

    DEFAULT_CSS = """
    TodoWidget {
        height: 1fr;
    }
    #todo-content {
        height: 1fr;
    }
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.todo_file = os.path.expanduser("~/.dash-cli-todos.json")
        self.todos = self.load_todos()
        self.selected_index = 0

    def compose(self) -> ComposeResult:
        yield Static(self._format_content(), id="todo-content")

    def on_mount(self) -> None:
        self.focus()
        self.refresh_todos()

    # --- rendering -------------------------------------------------------
    def _format_content(self) -> str:
        lines = ["[bold]Todo List[/bold]", ""]
        if not self.todos:
            lines.append("No todos yet. Press 'a' to add one.")
        else:
            for i, todo in enumerate(self.todos):
                done = todo.get("done", False)
                mark = "✓" if done else "○"
                text = todo["text"]
                if done:
                    text = f"[dim strike]{text}[/dim strike]"
                cursor = "❯" if i == self.selected_index else " "
                line = f"{cursor} {mark} {text}"
                if i == self.selected_index:
                    line = f"[reverse]{line}[/reverse]"
                lines.append(line)
        lines.append("")
        lines.append("[dim]a add · d delete · ↑/↓ move · enter toggle[/dim]")
        return "\n".join(lines)

    def refresh_todos(self) -> None:
        self.query_one("#todo-content", Static).update(self._format_content())

    # --- persistence -----------------------------------------------------
    def load_todos(self) -> list:
        if os.path.exists(self.todo_file):
            try:
                with open(self.todo_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    return data if isinstance(data, list) else []
            except (OSError, json.JSONDecodeError):
                return []
        return []

    def save_todos(self) -> None:
        try:
            with open(self.todo_file, "w", encoding="utf-8") as f:
                json.dump(self.todos, f, indent=2, ensure_ascii=False)
        except OSError:
            pass

    # --- actions ---------------------------------------------------------
    def action_add(self) -> None:
        def _on_dismiss(text: str | None) -> None:
            if text:
                self.add_todo(text)
            self.focus()

        self.app.push_screen(TodoInputScreen(), _on_dismiss)

    def action_delete(self) -> None:
        if self.todos:
            self.delete_todo(self.selected_index)

    def action_toggle(self) -> None:
        if self.todos:
            self.toggle_todo(self.selected_index)

    def action_cursor_up(self) -> None:
        if self.todos:
            self.selected_index = (self.selected_index - 1) % len(self.todos)
            self.refresh_todos()

    def action_cursor_down(self) -> None:
        if self.todos:
            self.selected_index = (self.selected_index + 1) % len(self.todos)
            self.refresh_todos()

    # --- mutations -------------------------------------------------------
    def add_todo(self, text: str) -> None:
        self.todos.append({"text": text, "done": False})
        self.selected_index = len(self.todos) - 1
        self.save_todos()
        self.refresh_todos()

    def toggle_todo(self, index: int) -> None:
        if 0 <= index < len(self.todos):
            self.todos[index]["done"] = not self.todos[index].get("done", False)
            self.save_todos()
            self.refresh_todos()

    def delete_todo(self, index: int) -> None:
        if 0 <= index < len(self.todos):
            self.todos.pop(index)
            self.selected_index = max(0, min(self.selected_index, len(self.todos) - 1))
            self.save_todos()
            self.refresh_todos()
