"""System stats widget."""

import psutil
from textual.widget import Widget
from textual.widgets import Static
from textual.reactive import reactive
from textual import on
import asyncio


class SystemStats(Widget):
    """Widget displaying system statistics."""

    DEFAULT_CSS = """
    SystemStats {
        height: auto;
    }
    """

    def compose(self):
        """Compose the widget layout."""
        yield Static("System Stats", classes="widget-title")
        yield Static(id="stats-content")

    def on_mount(self) -> None:
        """Start updating stats when mounted."""
        self.update_stats()
        self.set_interval(2, self.update_stats)

    def update_stats(self) -> None:
        """Update system statistics."""
        try:
            cpu_percent = psutil.cpu_percent(interval=0)
            memory = psutil.virtual_memory()
            disk = psutil.disk_usage('/')
            
            # Format with visual bars
            cpu_bar = self._make_bar(cpu_percent / 100)
            ram_bar = self._make_bar(memory.percent / 100)
            disk_bar = self._make_bar(disk.percent / 100)
            
            stats_text = f"""CPU  {cpu_bar} {cpu_percent:>5.1f}%
RAM  {ram_bar} {memory.percent:>5.1f}%  {memory.used // (1024**3)}GB / {memory.total // (1024**3)}GB
Disk {disk_bar} {disk.percent:>5.1f}%  {disk.used // (1024**3)}GB / {disk.total // (1024**3)}GB"""
            
            stats_widget = self.query_one("#stats-content", Static)
            stats_widget.update(stats_text)
        except Exception as e:
            stats_widget = self.query_one("#stats-content", Static)
            stats_widget.update(f"Error: {e}")
    
    def _make_bar(self, fraction: float, width: int = 10) -> str:
        """Create a visual progress bar."""
        filled = int(fraction * width)
        empty = width - filled
        return f"[{'█' * filled}{'░' * empty}]"
