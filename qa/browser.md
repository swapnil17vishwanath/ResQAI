# Browser, GIS and realtime validation

From `frontend`, run `npx playwright test --config playwright.qa.config.ts`. Point `TEST_BASE_URL` and `QA_PASSWORD` at the disposable demo instance. Desktop and mobile Chromium run by default. Install Firefox and WebKit and set `QA_ALL_ENGINES=1` for the compatibility lane. Existing lifecycle tests run via `npm run e2e`.

The QA suite checks sign-in and registration navigation by keyboard, input labels, dark rendering, narrow viewports, map markers and heatmap with tiles blocked, reports and administration navigation, browser geolocation through persisted analysis, and live feed recovery after reconnect. Manual accessibility checks remain screen-reader announcements, 200% zoom and contrast.

For GIS accuracy, compare browser mock coordinates, stored coordinates and the marker location. Exercise permission denial, bounds, pan/zoom, missing tiles and position updates. The implemented route is a direct line. Street routes, clustering, selectable basemap layers and live vehicle GPS are feature gaps.

WebSocket cases check incident, severity and resource events, order for sequential operations, reconnect and the subsequent dashboard state. The backend bounded-queue test checks that a slow subscriber can lose oldest events. Reconcile current state with HTTP; repeat with two API replicas for Redis. Pub/Sub messages are not a durable audit record.
