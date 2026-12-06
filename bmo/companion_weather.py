"""Current conditions and short forecasts from Open-Meteo."""
import re
from urllib.parse import urlencode

from .companion_client import CompanionError, json_request

GEOCODE = 'https://geocoding-api.open-meteo.com/v1/search'
FORECAST = 'https://api.open-meteo.com/v1/forecast'
ATTRIBUTION = 'https://open-meteo.com/'


def weather_question(text):
    normalized = text.strip().rstrip('?.!').replace('’', "'")
    match = re.fullmatch(
        r"(?:hey bmo[ ,]+)?(?:(?:what(?:'s| is) (?:the )?|tell me (?:the )?|how(?:'s| is) (?:the )?)?"
        r"(?:weather|forecast)(?: like)?(?: (today|tomorrow|right now))?"
        r"(?: (?:in|for) (.+)| (?:near me|around here|around me|here))?)",
        normalized, re.IGNORECASE,
    )
    if not match:
        return None
    when, city = match.groups()
    if city:
        tail = re.fullmatch(r'(.+?) (today|tomorrow|right now)', city, re.IGNORECASE)
        if tail:
            city, when = tail.groups()
    return city, (when or 'today').lower()


def condition(code):
    if code == 0:
        return 'clear skies'
    if code == 1:
        return 'mainly clear skies'
    if code == 2:
        return 'partly cloudy skies'
    if code == 3:
        return 'overcast skies'
    if code in (45, 48):
        return 'fog'
    if code in (51, 53, 55, 56, 57):
        return 'drizzle'
    if code in (61, 63, 65, 66, 67, 80, 81, 82):
        return 'rain'
    if code in (71, 73, 75, 77, 85, 86):
        return 'snow'
    if code in (95, 96, 99):
        return 'thunderstorms'
    return 'unavailable conditions'


def forecast(city, when, unit):
    if not city or len(city) > 100:
        raise CompanionError('Tell me a city, or set a default in Assistant settings.')
    try:
        matches = json_request(GEOCODE + '?' + urlencode(dict(name=city, count=5, language='en'))).get('results', [])
    except CompanionError:
        raise CompanionError('Couldn’t look up that city. Check Wi-Fi and try again.') from None
    if not matches:
        raise CompanionError('I couldn’t find that city. Try the city and state, or a ZIP code.')
    place = matches[0]
    name = ', '.join(dict.fromkeys(place[key] for key in ('name', 'admin1', 'country') if place.get(key)))
    params = dict(latitude=place['latitude'], longitude=place['longitude'], timezone='auto',
                  temperature_unit=unit, forecast_days=2,
                  current='temperature_2m,weather_code',
                  daily='temperature_2m_max,temperature_2m_min,precipitation_probability_max,weather_code')
    try:
        weather = json_request(FORECAST + '?' + urlencode(params))
    except CompanionError:
        raise CompanionError('Couldn’t reach the forecast service. Try again in a moment.') from None
    suffix = 'Fahrenheit' if unit == 'fahrenheit' else 'Celsius'
    try:
        daily = weather['daily']
        index = 1 if when == 'tomorrow' else 0
        high = round(daily['temperature_2m_max'][index])
        low = round(daily['temperature_2m_min'][index])
        chance = daily['precipitation_probability_max'][index]
        if index:
            result = (f'Tomorrow in {name}, expect {condition(daily["weather_code"][index])}, '
                      f'with a high of {high} and a low of {low} degrees {suffix}.')
        else:
            now = weather['current']
            result = (f'In {name}, it’s {round(now["temperature_2m"])} degrees {suffix} '
                      f'with {condition(now["weather_code"])}. '
                      f'Today’s high is {high}, and the low is {low}.')
        if chance is not None:
            result += f' The chance of precipitation is {chance} percent.'
        return result
    except (KeyError, TypeError, ValueError, IndexError):
        raise CompanionError('The forecast service did not return usable weather for that city.') from None
