"""Public, read-only hazard evidence for the staff dashboard."""
import asyncio
import csv
import io
import json
import logging
import os
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from math import asin, cos, radians, sin, sqrt
from typing import Literal
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

from openai import AsyncOpenAI, OpenAIError
from pydantic import BaseModel, ConfigDict, Field

from . import events
from .config import DEMO_MODE, ENABLE_OPENAI, OPENAI_MODEL

logger = logging.getLogger(__name__)
WEATHER_SOURCE = "https://open-meteo.com/en/docs"
QUAKE_SOURCE = "https://earthquake.usgs.gov/earthquakes/map/"
FIRE_SOURCE = "https://firms.modaps.eosdis.nasa.gov/map/"
FEEDS = {
    "weather": ("Open-Meteo forecast", WEATHER_SOURCE),
    "earthquakes": ("USGS earthquake feed", QUAKE_SOURCE),
    "fire": ("NASA FIRMS hotspots", FIRE_SOURCE),
}
DAY = timedelta(days=1)
FeedStatus = Literal["waiting", "current", "stale", "unavailable", "not_configured"]


class MonitorSettings(BaseModel):
    model_config = ConfigDict(hide_input_in_errors=True)
    mode: Literal["off", "live", "exercise"] = "off"
    area: str = Field(default="Pune, Maharashtra", min_length=1, max_length=100)
    latitude: float = Field(default=18.5204, ge=-85, le=85)
    longitude: float = Field(default=73.8567, ge=-180, le=180)
    radius_km: int = Field(default=100, ge=10, le=300)
    interval_seconds: int = Field(default=300, ge=60, le=3600)
    firms_key: str = Field(default="", pattern=r"^[A-Za-z0-9]*$")
    ai_review: bool = False

    @classmethod
    def from_environment(cls):
        return cls(
            mode=os.getenv("RESQAI_MONITOR_MODE", "off"),
            area=os.getenv("RESQAI_MONITOR_AREA", "Pune, Maharashtra"),
            latitude=os.getenv("RESQAI_MONITOR_LAT", "18.5204"),
            longitude=os.getenv("RESQAI_MONITOR_LON", "73.8567"),
            radius_km=os.getenv("RESQAI_MONITOR_RADIUS_KM", "100"),
            interval_seconds=os.getenv("RESQAI_MONITOR_INTERVAL", "300"),
            firms_key=os.getenv("RESQAI_FIRMS_KEY", ""),
            ai_review=os.getenv("RESQAI_MONITOR_AI_REVIEW") == "1",
        )


@dataclass(frozen=True)
class Signal:
    id: str
    title: str
    detail: str
    basis: Literal["Forecast", "Observation"]
    starts_at: datetime
    expires_at: datetime
    url: str
    latitude: float
    longitude: float


@dataclass
class Feed:
    label: str
    url: str
    status: FeedStatus = "waiting"
    updated_at: datetime | None = None
    signals: list[Signal] = field(default_factory=list)


class ReviewChoice(BaseModel):
    signal_id: str


def utcnow():
    return datetime.now(timezone.utc)


def download(url: str) -> str:
    request = Request(url, headers={"User-Agent": "ResQAI/1.0"})
    with urlopen(request, timeout=7) as response:
        data = response.read(2_000_001)
    if len(data) > 2_000_000:
        raise ValueError("Feed response too large")
    return data.decode("utf-8-sig")


def distance_km(settings: MonitorSettings, latitude: float, longitude: float) -> float:
    lat1, lat2 = radians(settings.latitude), radians(latitude)
    delta_lon = radians(longitude - settings.longitude)
    half_chord = sin((lat2 - lat1) / 2) ** 2 + cos(lat1) * cos(lat2) * sin(delta_lon / 2) ** 2
    return 12_742 * asin(sqrt(min(1, max(0, half_chord))))


def weather_signals(data: dict, now: datetime, settings: MonitorSettings) -> list[Signal]:
    hourly = data["hourly"]
    units = data["hourly_units"]
    if data["utc_offset_seconds"] != 0 or units["precipitation"] != "mm" or units["wind_gusts_10m"] != "km/h":
        raise ValueError("Unexpected weather feed units or time zone")
    hours = [datetime.fromisoformat(value).replace(tzinfo=timezone.utc) for value in hourly["time"]]
    upcoming = [(index, hour) for index, hour in enumerate(hours) if now < hour <= now + DAY]
    if len(upcoming) < 6:
        raise ValueError("Incomplete weather forecast")
    result = []
    for field_name, threshold, kind, title, unit in (
        ("precipitation", 12, "rain", "Heavy rainfall forecast", "mm in one hour"),
        ("wind_gusts_10m", 60, "gust", "Strong wind gusts forecast", "km/h"),
    ):
        series = hourly[field_name]
        values = [(float(series[index]), hour) for index, hour in upcoming if series[index] is not None]
        if not values:
            raise ValueError("Missing forecast values")
        peak, hour = max(values)
        if peak >= threshold:
            detail = f"Forecast peak of {peak:g} {unit} within 24 hours."
            if kind == "rain":
                detail += " Review local flood bulletins and drainage exposure."
            result.append(Signal(
                f"weather:{kind}:{hour.isoformat()}", title, detail,
                "Forecast", hour - timedelta(hours=1), hour, WEATHER_SOURCE,
                settings.latitude, settings.longitude,
            ))
    return result


def earthquake_signals(data: dict, now: datetime, settings: MonitorSettings) -> list[Signal]:
    result = []
    for entry in data["features"]:
        props = entry["properties"]
        if props.get("type") != "earthquake" or props["mag"] is None or props["mag"] < 2.5:
            continue
        longitude, latitude, *_ = entry["geometry"]["coordinates"]
        distance = distance_km(settings, latitude, longitude)
        occurred = datetime.fromtimestamp(props["time"] / 1000, timezone.utc)
        if distance > settings.radius_km or not now - DAY < occurred <= now:
            continue
        identifier = str(entry["id"])
        result.append(Signal(
            "usgs:" + identifier, f"M{props['mag']:g} earthquake recorded",
            f"USGS recorded the event approximately {distance:.0f} km from the monitoring center.",
            "Observation", occurred, occurred + DAY,
            "https://earthquake.usgs.gov/earthquakes/eventpage/" + quote(identifier, safe=""),
            latitude, longitude,
        ))
    return sorted(result, key=lambda item: item.starts_at, reverse=True)[:8]


def firms_areas(settings: MonitorSettings) -> list[str]:
    latitude, longitude = settings.latitude, settings.longitude
    lat_span = settings.radius_km / 110
    lon_span = settings.radius_km / (110 * cos(radians(abs(latitude) + lat_span)))
    west, east = longitude - lon_span, longitude + lon_span
    ranges = [(west, east)]
    if west < -180:
        ranges = [(west + 360, 180), (-180, east)]
    elif east > 180:
        ranges = [(west, 180), (-180, east - 360)]
    return [
        ",".join(f"{value:.4f}" for value in (left, latitude - lat_span, right, latitude + lat_span))
        for left, right in ranges
    ]


def fire_signals(payloads: list[str], now: datetime, settings: MonitorSettings) -> list[Signal]:
    result = {}
    for text in payloads:
        reader = csv.DictReader(io.StringIO(text))
        if not {"latitude", "longitude", "acq_date", "acq_time", "confidence"}.issubset(reader.fieldnames or []):
            raise ValueError("Unexpected satellite feed format")
        for row in reader:
            if row["confidence"] not in ("n", "h"):
                continue
            lat, lon = float(row["latitude"]), float(row["longitude"])
            distance = distance_km(settings, lat, lon)
            observed = datetime.strptime(row["acq_date"] + row["acq_time"].zfill(4), "%Y-%m-%d%H%M").replace(
                tzinfo=timezone.utc
            )
            if distance > settings.radius_km or not now - DAY < observed <= now:
                continue
            identifier = f"firms:{lat:.4f}:{lon:.4f}:{observed.isoformat()}"
            result[identifier] = Signal(
                identifier, "Satellite heat hotspot detected",
                f"NASA FIRMS reports a thermal anomaly about {distance:.0f} km from the center. Verify the cause locally.",
                "Observation", observed, observed + DAY, FIRE_SOURCE,
                lat, lon,
            )
    return sorted(result.values(), key=lambda item: item.starts_at, reverse=True)[:8]


async def fetch_signals(name: str, settings: MonitorSettings, now: datetime) -> list[Signal]:
    if name == "weather":
        params = urlencode({
            "latitude": settings.latitude, "longitude": settings.longitude, "forecast_hours": 25,
            "hourly": "precipitation,wind_gusts_10m", "timezone": "GMT", "wind_speed_unit": "kmh",
        })
        payload = await asyncio.to_thread(download, "https://api.open-meteo.com/v1/forecast?" + params)
        return weather_signals(json.loads(payload), now, settings)
    if name == "earthquakes":
        payload = await asyncio.to_thread(
            download, "https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/2.5_day.geojson"
        )
        return earthquake_signals(json.loads(payload), now, settings)
    prefix = f"https://firms.modaps.eosdis.nasa.gov/api/area/csv/{settings.firms_key}/VIIRS_NOAA20_NRT/"
    payloads = await asyncio.gather(*[
        asyncio.to_thread(download, prefix + area + "/1") for area in firms_areas(settings)
    ])
    return fire_signals(payloads, now, settings)


class HazardMonitor:
    def __init__(self, settings: MonitorSettings):
        self.settings = settings
        self.feeds = {name: Feed(*metadata) for name, metadata in FEEDS.items()}
        if settings.mode == "live" and not settings.firms_key:
            self.feeds["fire"].status = "not_configured"
        self.ai_review_id: str | None = None
        self.reviewed_ids: tuple[str, ...] = ()

    def snapshot(self):
        now = utcnow()
        return {
            "mode": self.settings.mode, "area": self.settings.area, "radius_km": self.settings.radius_km,
            "interval_seconds": self.settings.interval_seconds,
            "feeds": [{
                "label": feed.label, "url": feed.url, "status": feed.status, "updated_at": feed.updated_at,
                "signals": [signal for signal in feed.signals if signal.expires_at > now],
            } for feed in self.feeds.values()] if self.settings.mode != "off" else [],
            "ai_review_id": self.ai_review_id,
        }

    async def refresh_feed(self, name: str, feed: Feed, now: datetime):
        if feed.status == "not_configured":
            return
        try:
            signals = await fetch_signals(name, self.settings, now)
        except (OSError, ValueError, KeyError, TypeError, OverflowError, IndexError) as error:
            # FIRMS credentials appear in the request URL. Log only provider and error class.
            logger.warning("Local hazard feed %s unavailable (%s)", name, type(error).__name__)
            feed.status = "stale" if any(signal.expires_at > now for signal in feed.signals) else "unavailable"
            return
        feed.signals, feed.updated_at, feed.status = signals, now, "current"

    async def rank_review(self, now: datetime):
        active = [signal for feed in self.feeds.values() if feed.status == "current"
                  for signal in feed.signals if signal.expires_at > now]
        ids = tuple(sorted(signal.id for signal in active))
        if ids == self.reviewed_ids:
            return
        self.reviewed_ids, self.ai_review_id = ids, None
        if not active or not (self.settings.ai_review and ENABLE_OPENAI) or self.settings.mode != "live":
            return
        try:
            async with AsyncOpenAI(timeout=8, max_retries=0) as client:
                reply = await client.responses.parse(
                    model=OPENAI_MODEL, store=False, text_format=ReviewChoice,
                    instructions=("Select one supplied signal for a human operator to check first. "
                                  "Return only its ID. Use the evidence supplied, and do not infer new events."),
                    input=json.dumps([{"id": signal.id, "basis": signal.basis, "detail": signal.detail}
                                      for signal in active]),
                )
            if reply.output_parsed and reply.output_parsed.signal_id in ids:
                self.ai_review_id = reply.output_parsed.signal_id
        except (OpenAIError, ValueError) as error:
            logger.warning("Local hazard AI review unavailable (%s)", type(error).__name__)

    async def run(self):
        if self.settings.mode == "off":
            return
        while True:
            now = utcnow()
            if self.settings.mode == "exercise":
                hour = now.replace(minute=0, second=0, microsecond=0)
                for name, title, detail in (
                    ("weather", "Exercise rainfall forecast", "A fictional forecast exceeds the rainfall screening threshold."),
                    ("earthquakes", "Exercise earthquake observation", "A fictional M3.4 event was recorded near the monitoring center."),
                    ("fire", "Exercise satellite hotspot", "A fictional thermal anomaly needs local verification."),
                ):
                    feed = self.feeds[name]
                    feed.status, feed.updated_at = "current", now
                    feed.signals = [Signal(
                        "exercise:" + name, title, detail, "Forecast" if name == "weather" else "Observation",
                        hour, hour + DAY, feed.url,
                        self.settings.latitude, self.settings.longitude,
                    )]
            else:
                await asyncio.gather(*[self.refresh_feed(name, feed, now) for name, feed in self.feeds.items()])
            await self.rank_review(utcnow())
            events.broadcast({"type": "hazards.updated"})
            await asyncio.sleep(self.settings.interval_seconds)


def monitor_from_environment():
    settings = MonitorSettings.from_environment()
    if settings.mode == "exercise" and not DEMO_MODE:
        raise ValueError("Exercise monitoring requires RESQAI_DEMO=1")
    return HazardMonitor(settings)
