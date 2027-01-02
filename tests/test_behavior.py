"""Characterization tests: pin dash-cli's observable behavior.

These tests capture the *current* behavior of the dashboard widgets so that
refactoring can be verified against it. They deliberately assert exact output
strings (markup included), persistence semantics, and key-driven interaction.

Run with:  .venv/Scripts/python.exe -m unittest discover -s tests -v
"""

import asyncio
import calendar
import json
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from textual.app import App, ComposeResult
from textual.widgets import Input, Static

from dash_cli.app import DashboardApp
from dash_cli.widgets.clock import ClockWidget
from dash_cli.widgets.system_stats import SystemStats
from dash_cli.widgets.todo import TodoWidget
from dash_cli.widgets.weather import WeatherWidget


def content_of(static: Static) -> str:
    """Read the raw string last passed to Static.update()."""
    return static._Static__content


class HostApp(App):
    """Minimal headless host for a single widget."""

    def __init__(self, widget):
        super().__init__()
        self._widget = widget

    def compose(self) -> ComposeResult:
        yield self._widget


# --------------------------------------------------------------------------
# System stats: progress bars and formatted output
# --------------------------------------------------------------------------
class TestMakeBar(unittest.TestCase):
    def setUp(self):
        self.widget = SystemStats()

    def test_bar_fractions(self):
        cases = [0.0, 0.05, 0.1, 0.25, 0.5, 0.75, 0.999, 1.0]
        for fraction in cases:
            filled = int(fraction * 10)
            expected = "[" + "█" * filled + "░" * (10 - filled) + "]"
            self.assertEqual(self.widget._make_bar(fraction), expected, fraction)

    def test_bar_custom_width(self):
        self.assertEqual(self.widget._make_bar(0.5, width=20),
                         "[" + "█" * 10 + "░" * 10 + "]")
        self.assertEqual(self.widget._make_bar(0.0, width=4), "[░░░░]")
        self.assertEqual(self.widget._make_bar(1.0, width=4), "[████]")


class TestSystemStatsOutput(unittest.IsolatedAsyncioTestCase):
    """Full stats text with psutil/pynvml mocked to fixed values."""

    def _mocks(self, nvml_ok=True, gpu_raises=False):
        mem = SimpleNamespace(percent=45.6, used=7 * 1024**3 + 500 * 1024**2,
                              total=16 * 1024**3)
        stack = [
            mock.patch("dash_cli.widgets.system_stats.psutil.cpu_percent",
                       return_value=12.34),
            mock.patch("dash_cli.widgets.system_stats.psutil.virtual_memory",
                       return_value=mem),
        ]
        if nvml_ok:
            info = SimpleNamespace(used=2 * 1024**3, total=8 * 1024**3)
            if gpu_raises:
                side = RuntimeError("nvml gone")
                stack += [
                    mock.patch("dash_cli.widgets.system_stats.pynvml."
                               "nvmlDeviceGetHandleByIndex", side_effect=side),
                ]
            else:
                stack += [
                    mock.patch("dash_cli.widgets.system_stats.pynvml."
                               "nvmlDeviceGetHandleByIndex",
                               return_value=object()),
                    mock.patch("dash_cli.widgets.system_stats.pynvml."
                               "nvmlDeviceGetUtilizationRates",
                               return_value=SimpleNamespace(gpu=37)),
                    mock.patch("dash_cli.widgets.system_stats.pynvml."
                               "nvmlDeviceGetMemoryInfo", return_value=info),
                ]
        return stack

    async def _stats_text(self, nvml_initialized, nvml_ok=True, gpu_raises=False):
        widget = SystemStats()
        widget.nvml_initialized = nvml_initialized
        for m in self._mocks(nvml_ok=nvml_ok, gpu_raises=gpu_raises):
            m.start()
            self.addCleanup(m.stop)
        async with HostApp(widget).run_test(size=(80, 30)) as pilot:
            await pilot.pause()
            widget.update_stats()
            await pilot.pause()
            return content_of(widget.query_one("#stats-content", Static))

    async def test_with_gpu(self):
        text = await self._stats_text(nvml_initialized=True)
        self.assertEqual(text, (
            "CPU  [█░░░░░░░░░]  12.3%\n"
            "RAM  [████░░░░░░]  45.6%  7GB / 16GB\n"
            "GPU  [███░░░░░░░]  37.0%\n"
            "VRAM [██░░░░░░░░]  25.0%  2048MB / 8192MB"
        ))

    async def test_without_nvml(self):
        text = await self._stats_text(nvml_initialized=False)
        self.assertEqual(text, (
            "CPU  [█░░░░░░░░░]  12.3%\n"
            "RAM  [████░░░░░░]  45.6%  7GB / 16GB\n"
            "GPU  [░░░░░░░░░░]   0.0%\n"
            "VRAM [░░░░░░░░░░]   0.0%  0MB / 0MB"
        ))

    async def test_gpu_error_falls_back_to_zero(self):
        text = await self._stats_text(nvml_initialized=True, gpu_raises=True)
        self.assertIn("GPU  [░░░░░░░░░░]   0.0%", text)
        self.assertIn("VRAM [░░░░░░░░░░]   0.0%  0MB / 0MB", text)

    async def test_psutil_error_shows_message(self):
        widget = SystemStats()
        with mock.patch("dash_cli.widgets.system_stats.psutil.cpu_percent",
                        side_effect=RuntimeError("boom")):
            async with HostApp(widget).run_test(size=(80, 30)) as pilot:
                await pilot.pause()
                widget.update_stats()
                await pilot.pause()
                text = content_of(widget.query_one("#stats-content", Static))
        self.assertEqual(text, "Error: boom")


# --------------------------------------------------------------------------
# Clock / calendar
# --------------------------------------------------------------------------
class TestCalendar(unittest.TestCase):
    def setUp(self):
        self.widget = ClockWidget()

    def test_centered_and_content_rows(self):
        self.assertEqual(self.widget._centered_row("Hi"),
                         "║           Hi            ║")
        self.assertEqual(self.widget._content_row("Mo Tu"),
                         "║ Mo Tu                   ║")

    def _expected_week_row(self, week, current_day):
        """Independent reconstruction of a week row (visual width 23)."""
        cells = []
        for day in week:
            if day == 0:
                cells.append("   ")
            elif day == current_day:
                cells.append(f"[reverse]{day:2}[/reverse] ")
            else:
                cells.append(f"{day:2} ")
        text = "".join(cells).rstrip()
        visual = text.replace("[reverse]", "").replace("[/reverse]", "")
        return "║ " + text + " " * (23 - len(visual)) + " ║"

    def test_format_week_edges(self):
        # Leading blanks, highlighted current day, trailing blanks rstripped.
        week = [0, 0, 1, 2, 3, 4, 5]
        row = self.widget._format_week(week, current_day=3)
        self.assertEqual(row, self._expected_week_row(week, 3))
        # No trailing spaces inside the border beyond the fixed padding.
        self.assertEqual(len(row.replace("[reverse]", "").replace("[/reverse]", "")),
                         27)

    def test_format_week_full(self):
        week = list(range(8, 15))
        row = self.widget._format_week(week, current_day=10)
        self.assertEqual(row, self._expected_week_row(week, 10))

    def _expected_calendar(self, now):
        """Independent reconstruction of the calendar grid spec."""
        weeks = calendar.monthcalendar(now.year, now.month)
        top = "╔" + "═" * 25 + "╗"
        mid = "╠" + "═" * 25 + "╣"
        thin = "╟" + "─" * 25 + "╢"
        bottom = "╚" + "═" * 25 + "╝"
        month = now.strftime("%B %Y")
        lines = [top,
                 "║ " + f"{month:^23}" + " ║",
                 mid,
                 "║ " + "Mo Tu We Th Fr Sa Su".ljust(23) + " ║",
                 thin]
        for week in weeks:
            cells = []
            for day in week:
                if day == 0:
                    cells.append("   ")
                elif day == now.day:
                    cells.append(f"[reverse]{day:2}[/reverse] ")
                else:
                    cells.append(f"{day:2} ")
            text = "".join(cells).rstrip()
            visual = text.replace("[reverse]", "").replace("[/reverse]", "")
            lines.append("║ " + text + " " * (23 - len(visual)) + " ║")
        lines.append(bottom)
        return "\n".join(lines)

    def test_month_grids(self):
        dates = [
            datetime(2027, 1, 2),    # month starting Friday, 5 weeks
            datetime(2026, 6, 15),   # month starting Monday
            datetime(2026, 8, 31),   # 6-week month, current day on last row
            datetime(2027, 2, 1),    # 4-week February, day 1 highlighted
            datetime(2026, 12, 31),  # year boundary month
        ]
        for now in dates:
            with self.subTest(date=now.date()):
                got = self.widget._build_calendar(now)
                self.assertEqual(got, self._expected_calendar(now))
                # Every rendered line must have identical visual width.
                widths = {len(line.replace("[reverse]", "")
                              .replace("[/reverse]", ""))
                          for line in got.splitlines()}
                self.assertEqual(widths, {27})
                # Current day highlighted exactly once.
                self.assertEqual(got.count("[reverse]"), 1)

    def test_update_clock_format(self):
        now = datetime(2027, 1, 2, 13, 45, 7)
        expected_time = "13:45:07"
        expected_date = "Saturday, January 02, 2027"
        # update_clock uses datetime.now(); freeze it.
        with mock.patch("dash_cli.widgets.clock.datetime") as dt:
            dt.now.return_value = now
            dt.side_effect = lambda *a, **k: datetime(*a, **k)
            widget = ClockWidget()
            asyncio.run(self._run_clock(widget))
        text = self._clock_text
        self.assertTrue(text.startswith(expected_time + "\n" + expected_date + "\n\n"))
        self.assertIn(self.widget._build_calendar(now), text)

    async def _run_clock(self, widget):
        async with HostApp(widget).run_test(size=(80, 30)) as pilot:
            await pilot.pause()
            widget.update_clock()
            await pilot.pause()
            self._clock_text = content_of(widget.query_one("#clock-content", Static))


# --------------------------------------------------------------------------
# Todo: rendering, persistence, state mutations
# --------------------------------------------------------------------------
class TestTodoFormatting(unittest.TestCase):
    def _widget(self, todos, selected=0):
        w = TodoWidget()
        w.todos = todos
        w.selected_index = selected
        return w

    def test_empty(self):
        w = self._widget([])
        self.assertEqual(w._format_content(), (
            "[bold]Todo List[/bold]\n"
            "\n"
            "No todos yet. Press 'a' to add one.\n"
            "\n"
            "[dim]a add · d delete · ↑/↓ move · enter toggle[/dim]"
        ))

    def test_items_selection_and_done(self):
        todos = [{"text": "first", "done": False},
                 {"text": "second", "done": True},
                 {"text": "third", "done": False}]
        w = self._widget(todos, selected=1)
        self.assertEqual(w._format_content(), (
            "[bold]Todo List[/bold]\n"
            "\n"
            "  ○ first\n"
            "[reverse]❯ ✓ [dim strike]second[/dim strike][/reverse]\n"
            "  ○ third\n"
            "\n"
            "[dim]a add · d delete · ↑/↓ move · enter toggle[/dim]"
        ))
        # Selected line is wrapped in [reverse].
        self.assertIn("[reverse]❯ ✓ [dim strike]second[/dim strike][/reverse]",
                      w._format_content())

    def test_missing_done_key_defaults_false(self):
        w = self._widget([{"text": "legacy"}])
        self.assertIn("❯ ○ legacy", w._format_content())

    def test_bracket_text_is_rendered_literally(self):
        from rich.errors import MarkupError
        from rich.text import Text
        for text in ["fix [urgent] bug", "a [/] b", "call [bold]mom"]:
            with self.subTest(text=text):
                w = self._widget([{"text": text, "done": False}])
                out = w._format_content()
                # Markup must parse without error and keep the literal text.
                try:
                    plain = Text.from_markup(out).plain
                except MarkupError as e:
                    self.fail(f"todo text crashed markup parsing: {e}")
                self.assertIn(text, plain)


class TestTodoPersistence(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "todos.json"
        self.widget = TodoWidget()
        self.widget.todo_file = str(self.path)
        self.widget.todos = []

    def test_roundtrip_unicode(self):
        self.widget.todos = [{"text": "买牛奶 ✓", "done": True}]
        self.widget.save_todos()
        raw = self.path.read_text(encoding="utf-8")
        self.assertIn("买牛奶", raw)  # ensure_ascii=False
        self.widget.todos = []
        self.assertEqual(self.widget.load_todos(),
                         [{"text": "买牛奶 ✓", "done": True}])

    def test_missing_file(self):
        self.assertEqual(self.widget.load_todos(), [])

    def test_corrupt_json(self):
        self.path.write_text("{not json", encoding="utf-8")
        self.assertEqual(self.widget.load_todos(), [])

    def test_non_utf8_file(self):
        self.path.write_bytes(b"\xff\xfe not utf8")
        try:
            result = self.widget.load_todos()
        except UnicodeDecodeError:
            self.fail("non-UTF-8 file crashed load_todos")
        self.assertEqual(result, [])

    def test_non_list_json(self):
        self.path.write_text('{"a": 1}', encoding="utf-8")
        self.assertEqual(self.widget.load_todos(), [])

    def test_invalid_items_are_filtered_out(self):
        items = ["buy milk", {"done": True}, {"text": 42},
                 {"text": "ok", "done": False}]
        self.path.write_text(json.dumps(items), encoding="utf-8")
        self.assertEqual(self.widget.load_todos(),
                         [{"text": "ok", "done": False}])

    def test_save_oserror_does_not_raise_and_records_error(self):
        self.widget.todo_file = str(Path(self.tmp.name) / "no-such-dir" / "x.json")
        self.widget.todos = [{"text": "x", "done": False}]
        self.widget.save_todos()  # must not raise
        self.assertIsNotNone(self.widget._save_error)
        self.assertIn("Save failed", self.widget._format_content())

    def test_failed_save_keeps_previous_file_intact(self):
        self.widget.todos = [{"text": "old", "done": False}]
        self.widget.save_todos()
        self.widget.todos = [{"text": "new", "done": False}]
        with mock.patch("dash_cli.widgets.todo.json.dump",
                        side_effect=OSError("disk full")):
            self.widget.save_todos()
        raw = self.path.read_text(encoding="utf-8")
        self.assertNotEqual(raw, "", "previous file was truncated by failed save")
        self.assertEqual(json.loads(raw), [{"text": "old", "done": False}])
        self.assertIn("disk full", self.widget._format_content())
        # No stray temp file left behind.
        self.assertEqual([p.name for p in self.path.parent.iterdir()],
                         ["todos.json"])

    def test_save_error_cleared_on_next_success(self):
        with mock.patch("dash_cli.widgets.todo.json.dump",
                        side_effect=OSError("disk full")):
            self.widget.save_todos()
        self.assertIn("Save failed", self.widget._format_content())
        self.widget.todos = [{"text": "ok", "done": False}]
        self.widget.save_todos()
        self.assertNotIn("Save failed", self.widget._format_content())


class TestTodoMutations(unittest.TestCase):
    """State logic with rendering stubbed out (rendering tested above)."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.widget = TodoWidget()
        self.widget.todo_file = str(Path(self.tmp.name) / "todos.json")
        self.widget.todos = []
        self.widget.selected_index = 0
        self.refresh_calls = 0
        self.widget.refresh_todos = lambda: self._count_refresh()

    def _count_refresh(self):
        self.refresh_calls += 1

    def _saved(self):
        return json.loads(Path(self.widget.todo_file).read_text(encoding="utf-8"))

    def test_add_selects_new_and_persists(self):
        self.widget.add_todo("one")
        self.widget.add_todo("two")
        self.assertEqual(self.widget.todos,
                         [{"text": "one", "done": False},
                          {"text": "two", "done": False}])
        self.assertEqual(self.widget.selected_index, 1)
        self.assertEqual(self._saved(), self.widget.todos)
        self.assertEqual(self.refresh_calls, 2)

    def test_toggle_flips_only_target(self):
        self.widget.todos = [{"text": "a", "done": False},
                             {"text": "b", "done": True}]
        self.widget.toggle_todo(0)
        self.assertTrue(self.widget.todos[0]["done"])
        self.assertTrue(self.widget.todos[1]["done"])
        self.widget.toggle_todo(0)
        self.assertFalse(self.widget.todos[0]["done"])
        self.assertEqual(self._saved(), self.widget.todos)

    def test_toggle_legacy_item_without_done(self):
        self.widget.todos = [{"text": "legacy"}]
        self.widget.toggle_todo(0)
        self.assertTrue(self.widget.todos[0]["done"])

    def test_toggle_out_of_range_noop(self):
        self.widget.todos = [{"text": "a", "done": False}]
        self.widget.toggle_todo(5)
        self.widget.toggle_todo(-1)
        self.assertEqual(self.refresh_calls, 0)
        self.assertFalse(Path(self.widget.todo_file).exists())

    def test_delete_clamps_selection(self):
        self.widget.todos = [{"text": "a", "done": False},
                             {"text": "b", "done": False},
                             {"text": "c", "done": False}]
        self.widget.selected_index = 2
        self.widget.delete_todo(2)
        self.assertEqual(self.widget.selected_index, 1)
        self.widget.delete_todo(1)
        self.assertEqual(self.widget.selected_index, 0)
        self.widget.delete_todo(0)
        self.assertEqual(self.widget.selected_index, 0)
        self.assertEqual(self.widget.todos, [])
        self.assertEqual(self._saved(), [])

    def test_delete_out_of_range_noop(self):
        self.widget.todos = [{"text": "a", "done": False}]
        self.widget.delete_todo(3)
        self.assertEqual(len(self.widget.todos), 1)
        self.assertEqual(self.refresh_calls, 0)

    def test_cursor_wraps(self):
        self.widget.todos = [{"text": str(i), "done": False} for i in range(3)]
        self.widget.selected_index = 0
        self.widget.action_cursor_up()
        self.assertEqual(self.widget.selected_index, 2)
        self.widget.action_cursor_down()
        self.assertEqual(self.widget.selected_index, 0)
        self.widget.action_cursor_down()
        self.assertEqual(self.widget.selected_index, 1)
        self.assertEqual(self.refresh_calls, 3)

    def test_actions_on_empty_list_are_safe(self):
        self.widget.action_cursor_up()
        self.widget.action_cursor_down()
        self.widget.action_delete()
        self.widget.action_toggle()
        self.assertEqual(self.widget.selected_index, 0)
        self.assertEqual(self.refresh_calls, 0)


# --------------------------------------------------------------------------
# Weather
# --------------------------------------------------------------------------
WEATHER_PAYLOAD = {
    "current_condition": [{
        "temp_C": "28", "FeelsLikeC": "31", "humidity": "70",
        "weatherDesc": [{"value": "Partly cloudy"}],
        "windspeedKmph": "12", "winddir16Point": "SE",
    }]
}


class TestWeather(unittest.IsolatedAsyncioTestCase):
    async def _weather_text(self, response=None, exc=None):
        widget = WeatherWidget()
        fake = mock.Mock()
        if exc is not None:
            fake.json.side_effect = exc
        else:
            fake.json.return_value = response
        with mock.patch("dash_cli.widgets.weather.requests.get",
                        return_value=fake) as get:
            async with HostApp(widget).run_test(size=(80, 30)) as pilot:
                await pilot.pause()
                widget.update_weather()
                await pilot.pause()
                get.assert_called_with("https://wttr.in/Guangzhou?format=j1",
                                       timeout=5)
                return content_of(widget.query_one("#weather-content", Static))

    async def test_success_format(self):
        text = await self._weather_text(response=WEATHER_PAYLOAD)
        self.assertEqual(text, (
            "[bold]Guangzhou[/bold]  28°C  [dim](feels 31°C)[/dim]\n"
            "[dim]│[/dim] Partly cloudy\n"
            "[dim]│[/dim] Humidity: 70%\n"
            "[dim]│[/dim] Wind: 12 km/h SE"
        ))

    async def test_missing_fields_default_na(self):
        text = await self._weather_text(response={"current_condition": [{}]})
        self.assertEqual(text, (
            "[bold]Guangzhou[/bold]  N/A°C  [dim](feels N/A°C)[/dim]\n"
            "[dim]│[/dim] N/A\n"
            "[dim]│[/dim] Humidity: N/A%\n"
            "[dim]│[/dim] Wind: N/A km/h N/A"
        ))

    async def test_no_current_condition(self):
        self.assertEqual(await self._weather_text(response={}),
                         "Weather data unavailable")
        self.assertEqual(
            await self._weather_text(response={"current_condition": []}),
            "Weather data unavailable")

    async def test_request_exception(self):
        import requests
        widget = WeatherWidget()
        with mock.patch("dash_cli.widgets.weather.requests.get",
                        side_effect=requests.ConnectionError("offline")):
            async with HostApp(widget).run_test(size=(80, 30)) as pilot:
                await pilot.pause()
                widget.update_weather()
                await pilot.pause()
                text = content_of(widget.query_one("#weather-content", Static))
        self.assertEqual(text, "Weather error: offline")

    async def test_parse_error(self):
        text = await self._weather_text(exc=ValueError("bad json"))
        self.assertEqual(text, "Weather parse error: bad json")


# --------------------------------------------------------------------------
# Full app: headless smoke + key-driven todo interaction
# --------------------------------------------------------------------------
class TestAppSmoke(unittest.IsolatedAsyncioTestCase):
    async def test_dashboard_mounts_and_renders(self):
        with mock.patch("dash_cli.widgets.weather.requests.get") as get:
            get.return_value.json.return_value = WEATHER_PAYLOAD
            async with DashboardApp().run_test(size=(100, 35)) as pilot:
                await pilot.pause()
                app = pilot.app
                self.assertIsInstance(app.query_one(SystemStats), SystemStats)
                self.assertIsInstance(app.query_one(WeatherWidget), WeatherWidget)
                self.assertIsInstance(app.query_one(ClockWidget), ClockWidget)
                todo = app.query_one(TodoWidget)
                self.assertIsInstance(todo, TodoWidget)
                stats = content_of(app.query_one("#stats-content", Static))
                self.assertIn("CPU", stats)
                self.assertIn("RAM", stats)
                clock = content_of(app.query_one("#clock-content", Static))
                self.assertIn("╔", clock)
                weather = content_of(app.query_one("#weather-content", Static))
                self.assertIn("Guangzhou", weather)
                self.assertTrue(todo.has_focus)

    async def test_todo_key_flow(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path = Path(tmp.name) / "todos.json"
        with mock.patch("dash_cli.widgets.weather.requests.get") as get:
            get.return_value.json.return_value = WEATHER_PAYLOAD
            async with DashboardApp().run_test(size=(100, 35)) as pilot:
                await pilot.pause()
                todo = pilot.app.query_one(TodoWidget)
                # Isolate from the real user todo file.
                todo.todo_file = str(path)
                todo.todos = []
                todo.selected_index = 0
                todo.refresh_todos()

                # Add via modal.
                await pilot.press("a")
                await pilot.pause()
                inp = pilot.app.screen.query_one("#todo-input", Input)
                inp.value = "buy milk"
                await pilot.press("enter")
                await pilot.pause()
                self.assertEqual(todo.todos, [{"text": "buy milk", "done": False}])
                self.assertEqual(json.loads(path.read_text(encoding="utf-8")),
                                 todo.todos)
                self.assertTrue(todo.has_focus)

                # Cancel a second add with escape.
                await pilot.press("a")
                await pilot.pause()
                await pilot.press("escape")
                await pilot.pause()
                self.assertEqual(len(todo.todos), 1)
                self.assertTrue(todo.has_focus)

                # Add another, navigate, toggle, delete.
                await pilot.press("a")
                await pilot.pause()
                pilot.app.screen.query_one("#todo-input", Input).value = "walk dog"
                await pilot.press("enter")
                await pilot.pause()
                self.assertEqual(todo.selected_index, 1)
                await pilot.press("k")          # up -> index 0
                await pilot.pause()
                self.assertEqual(todo.selected_index, 0)
                await pilot.press("enter")      # toggle index 0
                await pilot.pause()
                self.assertTrue(todo.todos[0]["done"])
                await pilot.press("j")          # down -> index 1
                await pilot.pause()
                await pilot.press("d")          # delete index 1
                await pilot.pause()
                self.assertEqual(todo.todos, [{"text": "buy milk", "done": True}])
                self.assertEqual(todo.selected_index, 0)
                self.assertEqual(json.loads(path.read_text(encoding="utf-8")),
                                 todo.todos)


if __name__ == "__main__":
    unittest.main()
