"""Classify recent tip measurements using elapsed time and degrees Celsius."""

from collections import deque
from enum import StrEnum
from statistics import linear_regression

_WINDOW_SECONDS = 60
_MIN_SPAN_SECONDS = 30
_SETTLING_SECONDS = 20
_START_RATE = 0.30  # °C per minute
_STOP_RATE = 0.15


class Trend(StrEnum):
    """States exposed by the temperature trend sensor."""

    INITIALIZING = "initializing"
    HEATING = "heating"
    COOLING = "cooling"
    STABILIZING = "stabilizing"
    STABLE = "stable"


class TemperatureTrend:
    """Track one Bluetooth session, with hysteresis around a steady temperature."""

    def __init__(self) -> None:
        self.state = Trend.INITIALIZING
        self._samples: deque[tuple[float, float]] = deque()
        self._settling_since: float | None = None

    def update(self, now: float, temperature: float) -> None:
        """Add a valid tip measurement at a monotonic timestamp in seconds."""
        self._samples.append((now, temperature))
        while self._samples[0][0] < now - _WINDOW_SECONDS:
            self._samples.popleft()

        if len(self._samples) < 3 or now - self._samples[0][0] < _MIN_SPAN_SECONDS:
            self.state = Trend.INITIALIZING
            self._settling_since = None
            return

        times, temperatures = zip(*self._samples)
        rate = linear_regression(times, temperatures).slope * 60
        if rate >= _START_RATE or (self.state == Trend.HEATING and rate > _STOP_RATE):
            self.state = Trend.HEATING
            self._settling_since = None
        elif rate <= -_START_RATE or (self.state == Trend.COOLING and rate < -_STOP_RATE):
            self.state = Trend.COOLING
            self._settling_since = None
        elif self.state in (Trend.HEATING, Trend.COOLING):
            self.state = Trend.STABILIZING
            self._settling_since = now
        elif self._settling_since is None or now - self._settling_since >= _SETTLING_SECONDS:
            self.state = Trend.STABLE
            self._settling_since = None
