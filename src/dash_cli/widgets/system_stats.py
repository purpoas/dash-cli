"""System stats widget."""

import warnings

warnings.filterwarnings("ignore", message=".*pynvml.*deprecated.*")

import psutil
import pynvml
from textual.app import ComposeResult
from textual.widget import Widget
from textual.widgets import Static

MiB = 1024**2
GiB = 1024**3


class SystemStats(Widget):
    """Widget displaying CPU, RAM, GPU and VRAM usage."""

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

    def compose(self) -> ComposeResult:
        yield Static("System Stats", classes="widget-title")
        yield Static(id="stats-content")

    def on_mount(self) -> None:
        self.update_stats()
        self.set_interval(2, self.update_stats)

    def update_stats(self) -> None:
        stats_widget = self.query_one("#stats-content", Static)
        try:
            cpu_percent = psutil.cpu_percent(interval=0)
            memory = psutil.virtual_memory()
            gpu_load, vram_used, vram_total, vram_percent = self._read_gpu()

            stats_text = (
                f"CPU  {self._make_bar(cpu_percent / 100)} {cpu_percent:>5.1f}%\n"
                f"RAM  {self._make_bar(memory.percent / 100)} {memory.percent:>5.1f}%"
                f"  {memory.used // GiB}GB / {memory.total // GiB}GB\n"
                f"GPU  {self._make_bar(gpu_load / 100)} {gpu_load:>5.1f}%\n"
                f"VRAM {self._make_bar(vram_percent / 100)} {vram_percent:>5.1f}%"
                f"  {int(vram_used)}MB / {int(vram_total)}MB"
            )
            stats_widget.update(stats_text)
        except Exception as e:
            stats_widget.update(f"Error: {e}")

    def _read_gpu(self) -> tuple[float, float, float, float]:
        """Sample GPU 0 via NVML: (load %, VRAM used MB, total MB, used %).

        Returns zeros when NVML is unavailable. Values read before a failure
        are kept, matching the widget's best-effort sampling.
        """
        load = used = total = percent = 0.0
        if self.nvml_initialized:
            try:
                handle = pynvml.nvmlDeviceGetHandleByIndex(0)
                load = pynvml.nvmlDeviceGetUtilizationRates(handle).gpu
                memory_info = pynvml.nvmlDeviceGetMemoryInfo(handle)
                used = memory_info.used / MiB
                total = memory_info.total / MiB
                percent = memory_info.used / memory_info.total * 100
            except Exception:
                pass
        return load, used, total, percent

    def _make_bar(self, fraction: float, width: int = 10) -> str:
        """Create a visual progress bar."""
        filled = int(fraction * width)
        empty = width - filled
        return f"[{'█' * filled}{'░' * empty}]"
