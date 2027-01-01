"""Weather widget using wttr.in API."""

import requests
from textual.app import ComposeResult
from textual.widget import Widget
from textual.widgets import Static

CITY = "Guangzhou"
API_URL = f"https://wttr.in/{CITY}?format=j1"
REQUEST_TIMEOUT = 5
REFRESH_INTERVAL = 300  # seconds (5 minutes)


class WeatherWidget(Widget):
    """Widget displaying weather information from wttr.in."""

    DEFAULT_CSS = """
    WeatherWidget {
        height: auto;
    }
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.city = CITY
        self.api_url = API_URL

    def compose(self) -> ComposeResult:
        yield Static("Weather", classes="widget-title")
        yield Static(id="weather-content")

    def on_mount(self) -> None:
        self.update_weather()
        self.set_interval(REFRESH_INTERVAL, self.update_weather)

    def update_weather(self) -> None:
        weather_widget = self.query_one("#weather-content", Static)
        try:
            response = requests.get(self.api_url, timeout=REQUEST_TIMEOUT)
            data = response.json()
            if "current_condition" in data and data["current_condition"]:
                current = data["current_condition"][0]
                weather_widget.update(self._format_current(current))
            else:
                weather_widget.update("Weather data unavailable")
        except requests.RequestException as e:
            weather_widget.update(f"Weather error: {e}")
        except (KeyError, IndexError, ValueError) as e:
            weather_widget.update(f"Weather parse error: {e}")

    def _format_current(self, current: dict) -> str:
        """Render one wttr.in current_condition entry as display text."""
        temp = current.get("temp_C", "N/A")
        feels_like = current.get("FeelsLikeC", "N/A")
        humidity = current.get("humidity", "N/A")
        description = current.get("weatherDesc", [{}])[0].get("value", "N/A")
        wind_speed = current.get("windspeedKmph", "N/A")
        wind_dir = current.get("winddir16Point", "N/A")

        return (
            f"[bold]{self.city}[/bold]  {temp}°C  [dim](feels {feels_like}°C)[/dim]\n"
            f"[dim]│[/dim] {description}\n"
            f"[dim]│[/dim] Humidity: {humidity}%\n"
            f"[dim]│[/dim] Wind: {wind_speed} km/h {wind_dir}"
        )
