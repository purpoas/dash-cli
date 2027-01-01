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
        
        # Build calendar string with clear grid
        # Each line should be exactly 27 characters wide
        # Format: "║ " + 21 chars content + " ║" = 25 chars, but we need consistent width
        
        cal_lines = []
        cal_lines.append("╔═════════════════════════╗")
        cal_lines.append(f"║ {month_name:^23} ║")
        cal_lines.append("╠═════════════════════════╣")
        cal_lines.append("║ Mo Tu We Th Fr Sa Su    ║")
        cal_lines.append("╟─────────────────────────╢")
        
        for week in cal:
            # Build visual string for padding calculation
            visual_str = ""
            markup_str = "║ "
            
            for day in week:
                if day == 0:
                    visual_str += "   "
                    markup_str += "   "
                elif day == now.day:
                    visual_str += f"{day:2} "
                    markup_str += f"[reverse]{day:2}[/reverse] "
                else:
                    visual_str += f"{day:2} "
                    markup_str += f"{day:2} "
            
            # Pad visual string to 24 chars, then apply same padding to markup string
            visual_str = visual_str.rstrip()
            padding_needed = 24 - len(visual_str)
            
            # Add padding to markup string
            markup_str = markup_str.rstrip() + " " * padding_needed
            week_str = "║ " + markup_str[2:] + "║"  # Remove initial "║ " and add final "║"
            cal_lines.append(week_str)
        
        cal_lines.append("╚═════════════════════════╝")
        
        calendar_str = "\n".join(cal_lines)
        
        clock_text = f"""{time_str}
{date_str}

{calendar_str}"""
        
        clock_widget = self.query_one("#clock-content", Static)
        clock_widget.update(clock_text)
