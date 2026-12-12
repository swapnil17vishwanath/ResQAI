import asyncio
import json
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from app import hazards

NOW = datetime(2026, 8, 20, 12, tzinfo=timezone.utc)
LOCAL = hazards.MonitorSettings(mode="live", firms_key="fixture")
CSV_HEADER = "latitude,longitude,acq_date,acq_time,confidence\n"


def forecast(rain=12, wind=60):
    return {
        "utc_offset_seconds": 0,
        "hourly_units": {"precipitation": "mm", "wind_gusts_10m": "km/h"},
        "hourly": {
            "time": [(NOW + timedelta(hours=i)).replace(tzinfo=None).isoformat() for i in range(1, 8)],
            "precipitation": [rain] + [0] * 6,
            "wind_gusts_10m": [wind] + [0] * 6,
        },
    }


def event(identifier, latitude=18.52, longitude=73.86, age_hours=1, magnitude=3.4, kind="earthquake"):
    return {
        "id": identifier, "geometry": {"coordinates": [longitude, latitude, 10]},
        "properties": {"type": kind, "mag": magnitude, "time": int((NOW - timedelta(hours=age_hours)).timestamp() * 1000)},
    }


def test_forecast_thresholds_and_failure_on_unusable_data():
    signals = hazards.weather_signals(forecast(), NOW, LOCAL)
    assert [signal.title for signal in signals] == ["Heavy rainfall forecast", "Strong wind gusts forecast"]
    assert all(signal.basis == "Forecast" and signal.expires_at == NOW + timedelta(hours=1) for signal in signals)
    assert all((signal.latitude, signal.longitude) == (LOCAL.latitude, LOCAL.longitude) for signal in signals)
    assert hazards.weather_signals(forecast(11, 59), NOW, LOCAL) == []
    data = forecast()
    data["hourly"]["precipitation"] = [None] * 7
    with pytest.raises(ValueError, match="Missing"):
        hazards.weather_signals(data, NOW, LOCAL)
    with pytest.raises(ValueError, match="units"):
        hazards.weather_signals({**data, "utc_offset_seconds": 10}, NOW, LOCAL)
    with pytest.raises(ValueError, match="Incomplete"):
        hazards.weather_signals(forecast(), NOW + timedelta(hours=6), LOCAL)


def test_earthquake_radius_observation_window_and_satellite_confidence():
    earthquakes = {"features": [
        event("local"), event("remote", longitude=90), event("old", age_hours=25),
        event("smaller", magnitude=2.1), event("blast", kind="quarry blast"),
    ]}
    matches = hazards.earthquake_signals(earthquakes, NOW, LOCAL)
    assert [(row.id, row.basis) for row in matches] == [("usgs:local", "Observation")]
    assert (matches[0].latitude, matches[0].longitude) == (18.52, 73.86)
    useful = "18.52,73.86,2026-08-20,1100,n\n"
    rows = CSV_HEADER + useful + useful + "18.52,73.86,2026-08-20,1100,l\n18.52,90,2026-08-20,1100,h\n"
    hotspots = hazards.fire_signals([rows], NOW, LOCAL)
    assert len(hotspots) == 1 and "thermal anomaly" in hotspots[0].detail
    assert (hotspots[0].latitude, hotspots[0].longitude) == (18.52, 73.86)
    with pytest.raises(ValueError, match="format"):
        hazards.fire_signals(["Invalid key"], NOW, LOCAL)
    assert len(hazards.firms_areas(LOCAL)) == 1
    for longitude in (-179.9, 179.9):
        assert len(hazards.firms_areas(LOCAL.model_copy(update={"longitude": longitude}))) == 2


def test_fetches_the_correct_public_sources(monkeypatch):
    def download(url):
        if url.startswith("https://api.open-meteo.com/"):
            assert "forecast_hours=25" in url
            return json.dumps(forecast())
        if url.startswith("https://earthquake.usgs.gov/"):
            assert url.endswith("/2.5_day.geojson")
            return json.dumps({"features": [event("local")]})
        assert "/fixture/VIIRS_NOAA20_NRT/" in url
        return CSV_HEADER + "18.52,73.86,2026-08-20,1100,h\n"

    monkeypatch.setattr(hazards, "download", download)

    async def check():
        for name, count in (("weather", 2), ("earthquakes", 1), ("fire", 1)):
            assert len(await hazards.fetch_signals(name, LOCAL, NOW)) == count

    asyncio.run(check())


def test_refresh_keeps_unexpired_signals_and_recovers(monkeypatch):
    monitor = hazards.HazardMonitor(LOCAL)
    feed = monitor.feeds["weather"]
    signals = hazards.weather_signals(forecast(), NOW, LOCAL)

    async def succeeded(*_):
        return signals

    async def failed(*_):
        raise TimeoutError("fixture fail")

    async def run():
        monkeypatch.setattr(hazards, "fetch_signals", succeeded)
        await monitor.refresh_feed("weather", feed, NOW)
        assert feed.status == "current"
        assert feed.signals == signals
        monkeypatch.setattr(hazards, "fetch_signals", failed)
        await monitor.refresh_feed("weather", feed, NOW)
        assert feed.status == "stale" and feed.updated_at == NOW
        monkeypatch.setattr(hazards, "utcnow", lambda: NOW + timedelta(hours=2))
        await monitor.refresh_feed("weather", feed, hazards.utcnow())
        assert feed.status == "unavailable"
        assert not monitor.snapshot()["feeds"][0]["signals"]
        monkeypatch.setattr(hazards, "fetch_signals", succeeded)
        await monitor.refresh_feed("weather", feed, NOW)
        assert feed.status == "current"

    asyncio.run(run())


def test_optional_ai_review_only_accepts_current_known_signals(monkeypatch):
    monitor = hazards.HazardMonitor(LOCAL.model_copy(update={"ai_review": True}))
    feed = monitor.feeds["weather"]
    feed.status = "current"
    feed.signals = hazards.weather_signals(forecast(), NOW, LOCAL)
    calls = []

    class FakeClient:
        def __init__(self, **_):
            self.responses = SimpleNamespace(parse=self.parse)

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_):
            return None

        async def parse(self, **kwargs):
            calls.append(kwargs)
            assert kwargs["store"] is False
            candidate = "not-a-signal" if len(calls) == 1 else feed.signals[0].id
            return SimpleNamespace(output_parsed=hazards.ReviewChoice(signal_id=candidate))

    monkeypatch.setattr(hazards, "ENABLE_OPENAI", True)
    monkeypatch.setattr(hazards, "AsyncOpenAI", FakeClient)

    async def check():
        await monitor.rank_review(NOW)
        await monitor.rank_review(NOW)
        assert monitor.ai_review_id is None and len(calls) == 1
        feed.signals = feed.signals[:1]
        await monitor.rank_review(NOW)
        assert monitor.ai_review_id == feed.signals[0].id
        feed.status = "stale"
        await monitor.rank_review(NOW)
        assert monitor.ai_review_id is None

    asyncio.run(check())


def test_exercise_reaches_dashboard_automatically(monkeypatch, admin_client):
    monkeypatch.setattr(hazards, "utcnow", lambda: NOW)
    monitor = hazards.HazardMonitor(hazards.MonitorSettings(mode="exercise"))
    sent = []

    async def end_after_refresh(_):
        raise asyncio.CancelledError

    async def check():
        with monkeypatch.context() as scoped:
            scoped.setattr(hazards.asyncio, "sleep", end_after_refresh)
            scoped.setattr(hazards.events, "broadcast", sent.append)
            with pytest.raises(asyncio.CancelledError):
                await monitor.run()

    asyncio.run(check())
    assert sent == [{"type": "hazards.updated"}]
    monkeypatch.setattr(hazards, "DEMO_MODE", False)
    monkeypatch.setenv("RESQAI_MONITOR_MODE", "exercise")
    with pytest.raises(ValueError, match="RESQAI_DEMO"):
        hazards.monitor_from_environment()
    incidents_before = admin_client.get("/incident").json()
    from app.main import app

    monkeypatch.setattr(app.state, "hazard_monitor", monitor)
    response = admin_client.get("/hazards")
    assert response.status_code == 200
    snapshot = response.json()
    assert snapshot["mode"] == "exercise"
    assert snapshot["area"] == "Pune, Maharashtra"
    assert all(feed["status"] == "current" and len(feed["signals"]) == 1 for feed in snapshot["feeds"])
    assert all(
        (feed["signals"][0]["latitude"], feed["signals"][0]["longitude"]) == (18.5204, 73.8567)
        for feed in snapshot["feeds"]
    )
    assert admin_client.get("/incident").json() == incidents_before
