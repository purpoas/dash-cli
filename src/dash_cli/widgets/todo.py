"""Todo widget."""

from textual.widget import Widget
from textual.widgets import Static, ListView, ListItem, Label
from textual.reactive import reactive
import json
import os


class TodoWidget(Widget):
    """Widget displaying todo items."""

    DEFAULT_CSS = """
    TodoWidget {
        height: 1fr;
    }
    
    #todo-list {
        height: 1fr;
    }
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.todo_file = os.path.expanduser("~/.dash-cli-todos.json")
        self.todos = self.load_todos()

    def compose(self):
        """Compose the widget layout."""
        yield Static("Todo List", classes="widget-title")
        yield ListView(id="todo-list")
        yield Static("Press 'a' to add, 'd' to delete", classes="help-text")

    def on_mount(self) -> None:
        """Load todos when mounted."""
        self.refresh_todos()

    def load_todos(self) -> list:
        """Load todos from file."""
        if os.path.exists(self.todo_file):
            try:
                with open(self.todo_file, 'r') as f:
                    return json.load(f)
            except:
                return []
        return []

    def save_todos(self) -> None:
        """Save todos to file."""
        with open(self.todo_file, 'w') as f:
            json.dump(self.todos, f, indent=2)

    def refresh_todos(self) -> None:
        """Refresh the todo list display."""
        list_view = self.query_one("#todo-list", ListView)
        list_view.clear()
        
        if not self.todos:
            list_view.append(ListItem(Label("No todos yet. Press 'a' to add one.")))
        else:
            for i, todo in enumerate(self.todos):
                status = "✓" if todo.get('done') else "○"
                list_view.append(ListItem(Label(f"{status} {todo['text']}")))

    def add_todo(self, text: str) -> None:
        """Add a new todo item."""
        self.todos.append({'text': text, 'done': False})
        self.save_todos()
        self.refresh_todos()

    def toggle_todo(self, index: int) -> None:
        """Toggle a todo item's done status."""
        if 0 <= index < len(self.todos):
            self.todos[index]['done'] = not self.todos[index]['done']
            self.save_todos()
            self.refresh_todos()

    def delete_todo(self, index: int) -> None:
        """Delete a todo item."""
        if 0 <= index < len(self.todos):
            self.todos.pop(index)
            self.save_todos()
            self.refresh_todos()
