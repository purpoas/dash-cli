"""Clock and calendar widget."""

from datetime import datetime
from textual.widget import Widget
from textual.widgets import Static
import calendar

# Calendar layout constants
CONTENT_WIDTH = 23  # Width of content between borders (excluding padding spaces)
DAY_HEADERS = "Mo Tu We Th Fr Sa Su"
BOX_TOP = "╔═════════════════════════╗"
BOX_BOTTOM = "╚═════════════════════════╝"
BOX_SEPARATOR_DOUBLE = "╠═════════════════════════╣"
BOX_SEPARATOR_SINGLE = "╟─────────────────────────╢"
BORDER = "║"


class ClockWidget(Widget):
    """Widget displaying time and calendar."""

    DEFAULT_CSS = """
    ClockWidget {
        height: auto;
    }
    """

    def compose(self):
        """Compose the widget layout."""
        yield Static("Time & Calendar", classes="widget-title")
        yield Static(id="clock-content")

    def on_mount(self) -> None:
        """Start updating clock when mounted."""
        self.update_clock()
        self.set_interval(1, self.update_clock)

    def update_clock(self) -> None:
        """Update time and calendar display."""
        now = datetime.now()
        time_str = now.strftime("%H:%M:%S")
        date_str = now.strftime("%A, %B %d, %Y")
        calendar_str = self._build_calendar(now)

        clock_text = f"{time_str}\n{date_str}\n\n{calendar_str}"

        clock_widget = self.query_one("#clock-content", Static)
        clock_widget.update(clock_text)

    def _build_calendar(self, now: datetime) -> str:
        """Build the full calendar grid for the current month."""
        month_name = now.strftime("%B %Y")
        weeks = calendar.monthcalendar(now.year, now.month)

        lines = [
            BOX_TOP,
            self._centered_row(month_name),
            BOX_SEPARATOR_DOUBLE,
            self._content_row(DAY_HEADERS),
            BOX_SEPARATOR_SINGLE,
        ]

        for week in weeks:
            lines.append(self._format_week(week, now.day))

        lines.append(BOX_BOTTOM)
        return "\n".join(lines)

    def _centered_row(self, text: str) -> str:
        """Return a bordered row with centered text."""
        return f"{BORDER} {text:^{CONTENT_WIDTH}} {BORDER}"

    def _content_row(self, text: str) -> str:
        """Return a bordered row with left-aligned text, padded to CONTENT_WIDTH."""
        return f"{BORDER} {text:<{CONTENT_WIDTH}} {BORDER}"

    def _format_week(self, week: list[int], current_day: int) -> str:
        """Format a single week row with proper markup and alignment.

        Maintains separate visual and markup strings because Textual markup
        tags (e.g. [reverse]) count in string length but render with zero
        visual width, which would cause border misalignment.
        """
        visual_parts = []
        markup_parts = []

        for day in week:
            if day == 0:
                visual_parts.append("   ")
                markup_parts.append("   ")
            elif day == current_day:
                visual_parts.append(f"{day:2} ")
                markup_parts.append(f"[reverse]{day:2}[/reverse] ")
            else:
                visual_parts.append(f"{day:2} ")
                markup_parts.append(f"{day:2} ")

        visual_str = "".join(visual_parts).rstrip()
        markup_str = "".join(markup_parts).rstrip()

        # Pad both to the same visual width so borders align
        padding = " " * (CONTENT_WIDTH - len(visual_str))
        return f"{BORDER} {markup_str}{padding} {BORDER}"
