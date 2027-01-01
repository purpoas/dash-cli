"""Clock and calendar widget."""

from datetime import datetime
from textual.widget import Widget
from textual.widgets import Static
import calendar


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
        
        # Format time
        time_str = now.strftime("%H:%M:%S")
        date_str = now.strftime("%A, %B %d, %Y")
        
        # Generate calendar for current month
        cal = calendar.monthcalendar(now.year, now.month)
        month_name = now.strftime("%B %Y")
        
        # Build calendar string
        cal_lines = [f"  {month_name}"]
        cal_lines.append(" Mo Tu We Th Fr Sa Su")
        
        for week in cal:
            week_str = ""
            for day in week:
                if day == 0:
                    week_str += "   "
                elif day == now.day:
                    week_str += f"[reverse]{day:2}[/reverse] "
                else:
                    week_str += f"{day:2} "
            cal_lines.append(week_str.rstrip())
        
        calendar_str = "\n".join(cal_lines)
        
        clock_text = f"""{time_str}
{date_str}

{calendar_str}"""
        
        clock_widget = self.query_one("#clock-content", Static)
        clock_widget.update(clock_text)
