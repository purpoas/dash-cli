"""Weather widget using wttr.in API."""

import requests
from textual.widget import Widget
from textual.widgets import Static


class WeatherWidget(Widget):
    """Widget displaying weather information from wttr.in."""

    DEFAULT_CSS = """
    WeatherWidget {
        height: auto;
    }
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.city = "Guangzhou"
        self.api_url = f"https://wttr.in/{self.city}?format=j1"

    def compose(self):
        """Compose the widget layout."""
        yield Static("Weather", classes="widget-title")
        yield Static(id="weather-content")

    def on_mount(self) -> None:
        """Fetch weather when mounted."""
        self.update_weather()
        self.set_interval(300, self.update_weather)  # Update every 5 minutes

    def update_weather(self) -> None:
        """Update weather information from wttr.in."""
        weather_widget = self.query_one("#weather-content", Static)
        
        try:
            response = requests.get(self.api_url, timeout=5)
            data = response.json()
            
            if "current_condition" in data and data["current_condition"]:
                current = data["current_condition"][0]
                
                temp = current.get("temp_C", "N/A")
                feels_like = current.get("FeelsLikeC", "N/A")
                humidity = current.get("humidity", "N/A")
                description = current.get("weatherDesc", [{}])[0].get("value", "N/A")
                wind_speed = current.get("windspeedKmph", "N/A")
                wind_dir = current.get("winddir16Point", "N/A")
                
                weather_text = f"""[bold]{self.city}[/bold]  {temp}°C  [dim](feels {feels_like}°C)[/dim]
[dim]│[/dim] {description}
[dim]│[/dim] Humidity: {humidity}%
[dim]│[/dim] Wind: {wind_speed} km/h {wind_dir}"""
                
                weather_widget.update(weather_text)
            else:
                weather_widget.update("Weather data unavailable")
        except requests.RequestException as e:
            weather_widget.update(f"Weather error: {e}")
        except (KeyError, IndexError, ValueError) as e:
            weather_widget.update(f"Weather parse error: {e}")
