import requests
from flask import Blueprint, render_template, request, session

weather_bp = Blueprint("weather", __name__)

GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"

CITY_ALIASES = {
    "mangalore": "Mangaluru",
    "mangaluru": "Mangaluru"
}

WEATHER_CODES = {
    0: "Clear sky",
    1: "Mainly clear",
    2: "Partly cloudy",
    3: "Overcast",
    45: "Fog",
    48: "Depositing rime fog",
    51: "Light drizzle",
    53: "Moderate drizzle",
    55: "Dense drizzle",
    61: "Slight rain",
    63: "Moderate rain",
    65: "Heavy rain",
    71: "Slight snowfall",
    73: "Moderate snowfall",
    75: "Heavy snowfall",
    80: "Rain showers",
    81: "Moderate rain showers",
    82: "Violent rain showers",
    95: "Thunderstorm",
    96: "Thunderstorm with hail",
    99: "Thunderstorm with heavy hail"
}


def find_location(search_text):
    if not search_text or not search_text.strip():
        return {
            "status": "error",
            "message": "Please enter a city name."
        }

    search_text = search_text.strip()
    search_lower = search_text.lower()

    if search_lower in ("india", "america", "usa", "united states"):
        return {
            "status": "error",
            "message": "Please enter a city name, not only a country."
        }

    search_name = CITY_ALIASES.get(search_lower, search_text)

    try:
        response = requests.get(
            GEOCODING_URL,
            params={
                "name": search_name,
                "count": 10,
                "language": "en",
                "format": "json"
            },
            timeout=15
        )
        response.raise_for_status()
        results = response.json().get("results", [])

        if not results:
            return {
                "status": "error",
                "message": "City not found. Please check the spelling."
            }

        # Prefer Mangaluru in Karnataka for Mangalore input.
        if search_lower in ("mangalore", "mangaluru"):
            for place in results:
                if (
                    place.get("admin1", "").lower() == "karnataka"
                    and place.get("country", "").lower() == "india"
                ):
                    selected = place
                    break
            else:
                selected = results[0]
        else:
            selected = results[0]

        return {
            "status": "success",
            "name": selected.get("name", search_name),
            "state": selected.get("admin1", ""),
            "country": selected.get("country", ""),
            "latitude": selected["latitude"],
            "longitude": selected["longitude"],
            "timezone": selected.get("timezone", "auto")
        }

    except requests.RequestException:
        return {
            "status": "error",
            "message": "Unable to connect to the location service."
        }


def get_weather(location):
    if not location:
        return {
            "status": "error",
            "message": "Location information is missing."
        }

    try:
        response = requests.get(
            FORECAST_URL,
            params={
                "latitude": location["latitude"],
                "longitude": location["longitude"],
                "current": (
                    "temperature_2m,relative_humidity_2m,"
                    "precipitation,rain,weather_code,"
                    "wind_speed_10m"
                ),
                "daily": (
                    "weather_code,temperature_2m_max,"
                    "temperature_2m_min,"
                    "precipitation_probability_max,"
                    "precipitation_sum"
                ),
                "forecast_days": 3,
                "timezone": location.get("timezone", "auto")
            },
            timeout=20
        )
        response.raise_for_status()
        data = response.json()

        current = data.get("current", {})
        daily = data.get("daily", {})

        code = current.get("weather_code")

        current_weather = {
            "temperature": current.get("temperature_2m"),
            "humidity": current.get("relative_humidity_2m"),
            "rainfall": current.get("precipitation"),
            "rain": current.get("rain"),
            "wind_speed": current.get("wind_speed_10m"),
            "condition": WEATHER_CODES.get(code, "Unknown")
        }

        forecast = []

        dates = daily.get("time", [])

        for index, date in enumerate(dates):
            day_code = daily["weather_code"][index]

            forecast.append({
                "date": date,
                "condition": WEATHER_CODES.get(
                    day_code, "Unknown"
                ),
                "max_temperature": daily[
                    "temperature_2m_max"
                ][index],
                "min_temperature": daily[
                    "temperature_2m_min"
                ][index],
                "rain_probability": daily[
                    "precipitation_probability_max"
                ][index],
                "rainfall": daily[
                    "precipitation_sum"
                ][index]
            })

        alerts = []

        if code in (95, 96, 99):
            alerts.append({
                "level": "warning",
                "title": "Thunderstorm conditions",
                "message": (
                    "Thunderstorm conditions are reported. "
                    "Follow local weather guidance and avoid "
                    "unnecessary outdoor farm work."
                )
            })

        if current_weather["rainfall"] is not None:
            if current_weather["rainfall"] >= 10:
                alerts.append({
                    "level": "warning",
                    "title": "Rainfall observation",
                    "message": (
                        "Rainfall is currently elevated. "
                        "Check field drainage and avoid "
                        "unnecessary irrigation."
                    )
                })

        if forecast:
            high_rain_days = [
                day for day in forecast
                if (day["rain_probability"] or 0) >= 70
            ]

            if high_rain_days:
                alerts.append({
                    "level": "info",
                    "title": "High rain probability",
                    "message": (
                        "The forecast indicates a high chance "
                        "of rain on one or more upcoming days. "
                        "Plan field activities accordingly."
                    )
                })

        if not alerts:
            alerts.append({
                "level": "info",
                "title": "No rule-based alert",
                "message": (
                    "No alert condition was triggered by "
                    "the available weather data."
                )
            })

        return {
            "status": "success",
            "location": location,
            "current": current_weather,
            "forecast": forecast,
            "alerts": alerts,
            "source": "Open-Meteo",
            "disclaimer": (
                "Weather values are model-based estimates, "
                "not measurements from a farm weather station. "
                "Alerts are rule-based and are not official "
                "government warnings."
            )
        }

    except (requests.RequestException, KeyError, TypeError, ValueError):
        return {
            "status": "error",
            "message": "Unable to retrieve weather information."
        }


@weather_bp.before_request
def require_farmer_login():
    if "farmer_id" not in session:
        from flask import redirect, url_for
        return redirect(url_for("login"))


@weather_bp.route("/weather", methods=["GET", "POST"])
def weather():
    weather_data = None
    error = None
    searched_location = ""

    if request.method == "POST":
        searched_location = request.form.get(
            "location", ""
        ).strip()

        location = find_location(searched_location)

        if location.get("status") != "success":
            error = location.get("message")
        else:
            weather_data = get_weather(location)

            if weather_data.get("status") != "success":
                error = weather_data.get("message")
                weather_data = None

    return render_template(
        "weather.html",
        weather_data=weather_data,
        error=error,
        searched_location=searched_location
    )