"""Weather widget."""

import requests
from textual.widget import Widget
from textual.widgets import Static
from textual import on


class WeatherWidget(Widget):
    """Widget displaying weather information."""

    DEFAULT_CSS = """
    WeatherWidget {
        height: auto;
    }
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.city = "Beijing"  # Default city, can be made configurable
        self.api_key = None  # Set your API key here or use environment variable

    def compose(self):
        """Compose the widget layout."""
        yield Static("Weather", classes="widget-title")
        yield Static(id="weather-content")

    def on_mount(self) -> None:
        """Fetch weather when mounted."""
        self.update_weather()
        self.set_interval(300, self.update_weather)  # Update every 5 minutes

    def update_weather(self) -> None:
        """Update weather information."""
        weather_widget = self.query_one("#weather-content", Static)
        
        if not self.api_key:
            weather_widget.update("Weather API key not set.\nAdd your key in weather.py")
            return
        
        try:
            # Using OpenWeatherMap API as example
            url = f"http://api.openweathermap.org/data/2.5/weather?q={self.city}&appid={self.api_key}&units=metric"
            response = requests.get(url, timeout=5)
            data = response.json()
            
            if response.status_code == 200:
                temp = data['main']['temp']
                description = data['weather'][0]['description']
                humidity = data['main']['humidity']
                
                weather_text = f"""{self.city}: {temp:.1f}°C
{description.title()}
Humidity: {humidity}%"""
                weather_widget.update(weather_text)
            else:
                weather_widget.update(f"Weather error: {data.get('message', 'Unknown error')}")
        except Exception as e:
            weather_widget.update(f"Weather error: {e}")
