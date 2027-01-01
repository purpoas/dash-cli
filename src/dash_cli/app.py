"""Main dashboard application."""

from textual.app import App, ComposeResult
from textual.containers import Container, Horizontal, Vertical
from textual.widgets import Header, Footer, Static, Placeholder
from textual import on
import json
import os

from dash_cli.widgets.system_stats import SystemStats
from dash_cli.widgets.weather import WeatherWidget
from dash_cli.widgets.clock import ClockWidget


class DashboardApp(App):
    """A CLI dashboard application."""

    CSS_PATH = "dashboard.tcss"
    TITLE = "⚡ dash-cli"
    SUB_TITLE = "terminal dashboard"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.todo_file = os.path.expanduser("~/.dash-cli-todos.json")
        self.todos = self.load_todos()

    def compose(self) -> ComposeResult:
        """Compose the dashboard layout."""
        yield Header()
        
        # Main content area: two columns
        with Horizontal(id="main-content"):
            # Left column: System Stats + Weather (stacked)
            with Vertical(id="left-column"):
                yield SystemStats()
                yield WeatherWidget()
            
            # Right column: Time & Calendar (full height)
            with Vertical(id="right-column"):
                yield ClockWidget()
        
        # Bottom: Todo list full width
        with Vertical(id="todo-container"):
            yield Static(self._format_todo_content(), id="todo-content")
        
        yield Footer()

    def _format_todo_content(self) -> str:
        """Format the todo content."""
        lines = ["[bold]Todo List[/bold]", ""]
        
        if not self.todos:
            lines.append("No todos yet. Press 'a' to add one.")
        else:
            for i, todo in enumerate(self.todos):
                status = "✓" if todo.get('done') else "○"
                lines.append(f"{status} {todo['text']}")
        
        lines.append("")
        lines.append("[dim]Press 'a' to add, 'd' to delete[/dim]")
        return "\n".join(lines)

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
        content_widget = self.query_one("#todo-content", Static)
        content_widget.update(self._format_todo_content())

    def on_mount(self) -> None:
        """Called when the app is mounted."""
        pass


def main():
    """Entry point for the dashboard."""
    app = DashboardApp()
    app.run()


if __name__ == "__main__":
    main()
