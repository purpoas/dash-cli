"""System stats widget."""

import warnings
warnings.filterwarnings("ignore", message=".*pynvml.*deprecated.*")

import psutil
import pynvml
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

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.nvml_initialized = False
        try:
            pynvml.nvmlInit()
            self.nvml_initialized = True
        except Exception:
            pass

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
            
            # Get GPU stats
            gpu_load = 0
            gpu_memory_used = 0
            gpu_memory_total = 0
            gpu_memory_percent = 0
            
            if self.nvml_initialized:
                try:
                    handle = pynvml.nvmlDeviceGetHandleByIndex(0)
                    utilization = pynvml.nvmlDeviceGetUtilizationRates(handle)
                    gpu_load = utilization.gpu
                    
                    memory_info = pynvml.nvmlDeviceGetMemoryInfo(handle)
                    gpu_memory_used = memory_info.used / (1024**2)  # Convert to MB
                    gpu_memory_total = memory_info.total / (1024**2)  # Convert to MB
                    gpu_memory_percent = (memory_info.used / memory_info.total) * 100
                except Exception:
                    pass
            
            # Format with visual bars
            cpu_bar = self._make_bar(cpu_percent / 100)
            ram_bar = self._make_bar(memory.percent / 100)
            gpu_bar = self._make_bar(gpu_load / 100)
            gpu_mem_bar = self._make_bar(gpu_memory_percent / 100)
            
            stats_text = f"""CPU  {cpu_bar} {cpu_percent:>5.1f}%
RAM  {ram_bar} {memory.percent:>5.1f}%  {memory.used // (1024**3)}GB / {memory.total // (1024**3)}GB
GPU  {gpu_bar} {gpu_load:>5.1f}%
VRAM {gpu_mem_bar} {gpu_memory_percent:>5.1f}%  {int(gpu_memory_used)}MB / {int(gpu_memory_total)}MB"""
            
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
