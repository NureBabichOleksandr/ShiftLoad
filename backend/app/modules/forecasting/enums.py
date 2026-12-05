from enum import StrEnum


class ForecastSource(StrEnum):
    WEATHER_API = "weather_api"
    HISTORICAL = "historical"
    SCENARIO = "scenario"
