"""Main dashboard application."""

from textual.app import App, ComposeResult
from textual.containers import Container, Horizontal, Vertical
from textual.widgets import Header, Footer, Static, Placeholder
from textual import on

from dash_cli.widgets.system_stats import SystemStats
from dash_cli.widgets.weather import WeatherWidget
from dash_cli.widgets.todo import TodoWidget
from dash_cli.widgets.clock import ClockWidget


class DashboardApp(App):
    """A CLI dashboard application."""

    CSS_PATH = "dashboard.tcss"
    TITLE = "dash-cli"
    SUB_TITLE = "Your terminal dashboard"

    def compose(self) -> ComposeResult:
        """Compose the dashboard layout."""
        yield Header()
        
        with Horizontal(id="main-container"):
            with Vertical(id="left-panel"):
                yield SystemStats()
                yield WeatherWidget()
            
            with Vertical(id="right-panel"):
                yield ClockWidget()
                yield TodoWidget()
        
        yield Footer()

    def on_mount(self) -> None:
        """Called when the app is mounted."""
        pass


def main():
    """Entry point for the dashboard."""
    app = DashboardApp()
    app.run()


if __name__ == "__main__":
    main()
