# Automatic local hazard monitoring

The Emergency operations dashboard checks configured public feeds in the background. The monitor shows the source, forecast or observation time, and the most recent successful check. Updates arrive through the existing WebSocket. The dashboard also polls the cached snapshot. Reports, simulations and team assignments use their existing workflow.

The Live Map places detected hazards on a separately toggled purple-diamond layer. Forecast markers use the configured monitoring point. Earthquake and satellite markers use the coordinates published by their feeds. The popup shows the source and time window, and signals at the same point share a marker. Incident filters and the incident heatmap apply to reported incidents and simulations, and the **Detected hazards** toggle controls hazard markers.

| Evidence | What appears on the dashboard | Source |
| --- | --- | --- |
| Weather outlook | Hourly forecast rain at or above 12 mm or wind gusts at or above 60 km/h within 24 hours. These are app screening thresholds. Rainfall is a precursor staff can compare with local flood bulletins. | [Open-Meteo forecast](https://open-meteo.com/en/docs) |
| Local earthquake observations | Recent earthquakes from the magnitude 2.5+ past-day feed within the configured radius. This evidence reports events that already occurred. | [USGS earthquake feeds](https://earthquake.usgs.gov/earthquakes/feed/v1.0/geojson.php) |
| Satellite hotspot observations | Recent nominal- or high-confidence thermal anomalies within the radius. A hotspot may have several causes and needs local verification. | [NASA FIRMS area API](https://firms.modaps.eosdis.nasa.gov/api/area) |

## Configure the area and feeds

Defaults are Pune, Maharashtra, with a weather forecast at `18.5204, 73.8567` and a 100 km observation radius. Set `RESQAI_MONITOR_AREA`, `RESQAI_MONITOR_LAT`, `RESQAI_MONITOR_LON`, and `RESQAI_MONITOR_RADIUS_KM` in your deployment, then restart the API. The weather forecast represents the configured point. The radius applies to earthquakes and satellite hotspots.

- `RESQAI_MONITOR_MODE=live` checks public feeds. The example Compose environment enables it for non-commercial demonstrations. The API defaults to `off` when no mode is supplied. Review provider terms before deploying commercially. [Open-Meteo API terms](https://open-meteo.com/en/terms).
- `RESQAI_MONITOR_INTERVAL=300` checks feeds every five minutes. One background monitor runs per API process and serves its in-memory snapshot. Keep the interval appropriate to feed limits.
- Provide `RESQAI_FIRMS_KEY` on the API server to enable satellite hotspots. Without a key, the weather and earthquake feeds still run. [Request a NASA FIRMS key](https://firms.modaps.eosdis.nasa.gov/api/map_key/).
- Set `RESQAI_MONITOR_AI_REVIEW=1` together with `ENABLE_OPENAI=1` and the existing server-side OpenAI key to enable AI-assisted prioritization. The model receives public signals only and selects an existing signal for first review. The feed observations and forecast screening work without OpenAI.
- `RESQAI_MONITOR_MODE=exercise` creates clearly labeled fictional signals in a demo environment. It does not call the public feeds. This mode is useful for a walkthrough when nothing meets the thresholds.

An unavailable feed is marked separately from a successful check with no matching signals. Staff can open the source to verify a signal and then decide whether to file a report or coordinate a response. The monitor does not dispatch teams.
