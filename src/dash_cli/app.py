"""Main dashboard application."""

from textual.app import App, ComposeResult
from textual.containers import Horizontal, Vertical
from textual.widgets import Header, Footer

from dash_cli.widgets.system_stats import SystemStats
from dash_cli.widgets.weather import WeatherWidget
from dash_cli.widgets.clock import ClockWidget
from dash_cli.widgets.todo import TodoWidget
from dash_cli.widgets.token_plan import TokenPlanWidget


class DashboardApp(App):
    """A CLI dashboard application."""

    CSS_PATH = "dashboard.tcss"
    TITLE = "⚡ dash-cli"
    SUB_TITLE = "terminal dashboard"

    def compose(self) -> ComposeResult:
        """Compose the dashboard layout."""
        yield Header()

        # Main content area: two columns
        with Horizontal(id="main-content"):
            # Left column: System Stats + Weather (stacked)
            with Vertical(id="left-column"):
                yield SystemStats()
                yield WeatherWidget()

            # Right column: Clock/Calendar (left half) + Token Plan (right half)
            with Horizontal(id="right-column"):
                yield ClockWidget()
                yield TokenPlanWidget()

        # Bottom: interactive todo list, full width
        with Vertical(id="todo-container"):
            yield TodoWidget()

        yield Footer()


def main() -> None:
    """Entry point for the dashboard."""
    DashboardApp().run()


if __name__ == "__main__":
    main()
