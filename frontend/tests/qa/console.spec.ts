import { expect, test, type Page } from "@playwright/test";

const adminEmail = process.env.QA_EMAIL || "operator@resqai.local";
const adminPassword = process.env.QA_PASSWORD;
const REPORT = {
  title: "QA fire report", description: "Synthetic fire observed in the practice area.",
  location: "QA sector", latitude: 18.52, longitude: 73.856, people: 100, injuries: 20,
  location_risk: 5, weather: 5, damage: 5,
};

function adminCredentials() {
  if (!adminPassword) throw new Error("Set QA_PASSWORD to the disposable demo operator password.");
  return { email: adminEmail, password: adminPassword };
}

async function signIn(page: Page) {
  const credentials = adminCredentials();
  await page.goto("/");
  await page.getByLabel("Email", { exact: true }).fill(credentials.email);
  await page.getByLabel("Password", { exact: true }).fill(credentials.password);
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByRole("heading", { name: "Emergency operations" })).toBeVisible();
}

test.beforeEach(async ({ page }) => {
  await page.route("https://tile.openstreetmap.org/**", route => route.abort());
});

test("exercise monitoring automatically shows labeled evidence on the dashboard", async ({ page }) => {
  test.skip(process.env.QA_HAZARD_EXERCISE !== "1", "Use an isolated API in exercise monitoring mode.");
  await signIn(page);
  const monitor = page.getByRole("region", { name: "Local hazard monitor" });
  await expect(monitor.getByText("Exercise mode · Fictional monitoring signals")).toBeVisible();
  await expect(monitor.getByText("Exercise rainfall forecast")).toBeVisible();
  await expect(monitor.getByText("Exercise earthquake observation")).toBeVisible();
  await expect(monitor.getByText("Exercise satellite hotspot")).toBeVisible();
  await expect(monitor.getByRole("link", { name: "Check source" })).toHaveCount(3);
  await expect(monitor.getByText(/Team assignment requires an operator/)).toBeVisible();

  await page.getByRole("navigation").getByRole("link", { name: "Live map", exact: true }).click();
  const map = page.getByLabel("Incident and team location map");
  const markers = map.locator(".hazard-marker");
  const teams = map.locator(".team-marker");
  const toggle = page.getByRole("checkbox", { name: "Detected hazards" });
  await expect(toggle).toBeChecked();
  await expect(markers).toHaveCount(1);
  await expect(teams.first()).toBeVisible();
  await markers.first().click();
  const popup = map.locator(".hazard-popup");
  await expect(popup.getByText("Exercise rainfall forecast")).toBeVisible();
  await expect(popup.getByText("Exercise earthquake observation")).toBeVisible();
  await expect(popup.getByText("Exercise satellite hotspot")).toBeVisible();
  await expect(popup.getByRole("link", { name: "Check source" })).toHaveCount(3);
  await page.getByLabel("Incident type", { exact: true }).selectOption("Fire");
  await expect(markers).toHaveCount(1);
  await page.getByLabel("Incident type", { exact: true }).selectOption("");
  await toggle.uncheck();
  await expect(markers).toHaveCount(0);
  await expect(teams.first()).toBeVisible();
  await toggle.check();
  await expect(markers).toHaveCount(1);
});

test("login and registration expose labeled fields and usable keyboard focus", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Sign in to ResQAI");
  await page.getByLabel("Email", { exact: true }).focus();
  await page.keyboard.press("Tab");
  await expect(page.getByLabel("Password", { exact: true })).toBeFocused();
  await page.keyboard.press("Tab");
  await expect(page.getByRole("button", { name: "Sign in" })).toBeFocused();
  await page.keyboard.press("Tab");
  await expect(page.getByRole("link", { name: "Create account" })).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(page).toHaveURL(/\/register$/);
  await expect(page.getByLabel("Confirm password")).toBeVisible();
});

test("dark shell and responsive navigation keep core pages reachable", async ({ page }) => {
  await page.emulateMedia({ colorScheme: "light" });
  await signIn(page);
  expect(await page.evaluate(() => getComputedStyle(document.documentElement).colorScheme)).toBe("dark");
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(
    await page.evaluate(() => window.innerWidth),
  );
  const navigation = page.getByRole("navigation", { name: "Main navigation" });
  await navigation.getByRole("link", { name: "Live map" }).click();
  await expect(page.getByLabel("Incident and team location map")).toBeVisible();
  await expect(page.locator(".leaflet-interactive").first()).toBeVisible();
  await page.getByRole("button", { name: "Show heatmap" }).click();
  await expect(page.locator(".leaflet-heatmap-layer")).toBeVisible();
  await page.getByRole("button", { name: "Hide heatmap" }).click();
  await expect(page.locator(".leaflet-heatmap-layer")).toHaveCount(0);
  await navigation.getByRole("link", { name: "Reports" }).click();
  await expect(page.getByRole("heading", { name: "Executive reports" })).toBeVisible();
  await navigation.getByRole("link", { name: "Administration" }).click();
  await expect(page.getByRole("heading", { name: "Register response team" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Recent activity" })).toBeVisible();
});

test("report accepts browser coordinates and persists assessed details", async ({ page, context, baseURL }) => {
  await context.grantPermissions(["geolocation"], { origin: baseURL });
  await context.setGeolocation({ latitude: 18.521234, longitude: 73.856789 });
  await signIn(page);
  await page.getByRole("link", { name: "Report incident" }).click();
  await page.getByLabel("Title").fill("QA geolocation report");
  await page.getByLabel("Location name").fill("QA point");
  await page.getByLabel("Incident type (optional)").selectOption("Fire");
  await page.getByLabel("Description").fill(REPORT.description);
  await page.getByRole("button", { name: "Use my location" }).click();
  await expect(page.getByLabel("Latitude")).toHaveValue("18.521234");
  await expect(page.getByLabel("Longitude")).toHaveValue("73.856789");
  await page.getByRole("button", { name: "Submit incident" }).click();
  await expect(page.getByRole("heading", { name: "QA geolocation report" })).toBeVisible();
  await expect(page.getByText(/Reported as Fire/)).toBeVisible();
  await page.getByRole("button", { name: "Run analysis", exact: true }).click();
  await expect(page.getByText("Assessment source · rules")).toBeVisible();
  await expect(page.getByText("report generator", { exact: true })).toBeVisible();
  const id = page.url().split("/").at(-1);
  expect((await context.request.delete("/api/incident/" + id)).status()).toBe(204);
});

test("an interrupted WebSocket reconnects and dashboard receives durable updates", async ({ page, context }) => {
  let connections = 0;
  const frames: unknown[] = [];
  await page.routeWebSocket("**/api/ws", socket => {
    connections += 1;
    if (connections === 1) {
      void socket.close({ code: 1012, reason: "QA exercise reconnect" });
      return;
    }
    const upstream = socket.connectToServer();
    upstream.onMessage(message => {
      if (typeof message === "string") frames.push(JSON.parse(message));
      socket.send(message);
    });
  });
  await signIn(page);
  await expect.poll(() => connections, { timeout: 10000 }).toBeGreaterThanOrEqual(2);
  await expect(page.getByText("Live updates", { exact: true })).toBeVisible();
  const title = "QA live incident " + Date.now();
  const created = await context.request.post("/api/incident", { data: { ...REPORT, title } });
  expect(created.status()).toBe(201);
  const { id } = await created.json();
  try {
    await expect.poll(() => frames).toContainEqual({ type: "incident.created" });
    await expect(page.getByRole("link", { name: new RegExp(title) }).first()).toBeVisible();
    expect((await context.request.post("/api/analyze/" + id)).status()).toBe(200);
    await expect.poll(() => frames).toContainEqual({ type: "severity.changed" });
    const team = (await (await context.request.get("/api/resources")).json())
      .find((item: { id: number; status: string }) => item.status === "Available");
    expect(team).toBeDefined();
    expect((await context.request.post("/api/allocate/" + id, { data: { team_id: team.id } })).status()).toBe(201);
    await expect.poll(() => frames).toContainEqual({ type: "resource.assigned" });
    await expect.poll(() => frames).toContainEqual({ type: "team.status" });
    const events = frames.map(frame => (frame as { type: string }).type);
    expect(events.indexOf("incident.created")).toBeLessThan(events.indexOf("severity.changed"));
    expect(events.indexOf("severity.changed")).toBeLessThan(events.indexOf("resource.assigned"));
  } finally {
    expect((await context.request.delete("/api/incident/" + id)).status()).toBe(204);
  }
});

test("staff can combine source and type in Incidents and Live map", async ({ page, context }) => {
  await signIn(page);
  const title = "QA submitted incident " + Date.now();
  const created = await context.request.post("/api/incident", { data: { ...REPORT, title, reported_category: "Fire" } });
  expect(created.status()).toBe(201);
  const { id: submittedId } = await created.json();
  const simulation = await context.request.post("/api/simulate", { data: { category: "Fire", count: 1 } });
  expect(simulation.status()).toBe(201);
  const [{ id: simulationId }] = await simulation.json();
  const earthquake = await context.request.post("/api/simulate", { data: { category: "Earthquake", count: 1 } });
  expect(earthquake.status()).toBe(201);
  const [{ id: earthquakeId }] = await earthquake.json();
  try {
    await page.getByRole("navigation").getByRole("link", { name: "Administration" }).click();
    const history = page.getByRole("region", { name: "Incident history" });
    const source = history.getByLabel("Incident source");
    const simulationType = history.getByLabel("Simulation type");
    const submitted = history.getByText(title, { exact: true });
    const generated = history.locator('a[href="/incidents/' + simulationId + '"]').first();
    const otherType = history.locator('a[href="/incidents/' + earthquakeId + '"]').first();
    await expect(submitted).toBeVisible();
    await expect(generated).toBeVisible();
    await expect(simulationType.locator("option")).toHaveText(["All simulation types", "Flood", "Fire", "Earthquake"]);
    await simulationType.selectOption("Fire");
    await expect(source).toHaveValue("simulation");
    await expect(generated).toBeVisible();
    await expect(otherType).toHaveCount(0);
    await expect(submitted).toHaveCount(0);
    await simulationType.selectOption("Earthquake");
    await expect(otherType).toBeVisible();
    await expect(generated).toHaveCount(0);
    await source.selectOption("submitted");
    await expect(simulationType).toHaveValue("");
    await expect(submitted).toBeVisible();
    await expect(generated).toHaveCount(0);
    await source.selectOption("");
    await expect(generated).toBeVisible();
    await expect(submitted).toBeVisible();

    await page.getByRole("navigation").getByRole("link", { name: "Incidents", exact: true }).click();
    const queue = page.getByRole("region", { name: "Incident queue" });
    const queueType = queue.getByLabel("Incident type", { exact: true });
    const queueSource = queue.getByLabel("Incident source");
    const queueSubmitted = queue.getByText(title, { exact: true });
    const queueFire = queue.locator('a[href="/incidents/' + simulationId + '"]').first();
    const queueEarthquake = queue.locator('a[href="/incidents/' + earthquakeId + '"]').first();
    await expect(queueType.locator("option")).toHaveText(["All incident types", "Flood", "Fire", "Earthquake"]);
    await expect(queue.getByRole("combobox")).toHaveCount(3);
    await queueType.selectOption("Fire");
    await expect(queueSubmitted).toBeVisible();
    await expect(queueFire).toBeVisible();
    await expect(queueEarthquake).toHaveCount(0);
    await queueSource.selectOption("simulation");
    await expect(queueType).toHaveValue("Fire");
    await expect(queueSubmitted).toHaveCount(0);
    await queueType.selectOption("Earthquake");
    await expect(queueEarthquake).toBeVisible();
    await expect(queueFire).toHaveCount(0);
    await queueType.selectOption("Fire");
    await queueSource.selectOption("submitted");
    await expect(queueType).toHaveValue("Fire");
    await expect(queueSubmitted).toBeVisible();
    await expect(queueFire).toHaveCount(0);
    await queueSource.selectOption("");
    await queueType.selectOption("");
    await expect(queueFire).toBeVisible();

    await page.getByRole("navigation").getByRole("link", { name: "Live map", exact: true }).click();
    const map = page.getByLabel("Incident and team location map");
    const mapType = page.getByLabel("Incident type", { exact: true });
    const mapSource = page.getByLabel("Incident source");
    const teamMarkers = map.locator(".team-marker");
    const incidentMarkers = map.locator(".incident-marker");
    const heatmap = map.locator(".leaflet-heatmap-layer");
    await expect(teamMarkers.first()).toBeVisible();
    await page.getByRole("button", { name: "Show heatmap" }).click();
    await expect(heatmap).toBeVisible();
    await mapSource.selectOption("simulation");
    for (const type of ["Fire", "Earthquake"]) {
      const matching = await (await context.request.get("/api/incident?simulation_type=" + type)).json();
      expect(matching.length).toBeGreaterThan(0);
      await mapType.selectOption(type);
      await expect(incidentMarkers).toHaveCount(matching.length);
      await expect(teamMarkers).toHaveCount(0);
      await expect(heatmap).toBeVisible();
    }
    const submittedFires = await (await context.request.get("/api/incident?submitted_type=Fire")).json();
    expect(submittedFires.some((item: { id: number }) => item.id === submittedId)).toBe(true);
    await mapType.selectOption("Fire");
    await mapSource.selectOption("submitted");
    await expect(mapType).toHaveValue("Fire");
    await expect(incidentMarkers).toHaveCount(submittedFires.length);
    await expect(teamMarkers).toHaveCount(0);
    await expect(heatmap).toBeVisible();
    await page.route(/\/api\/incident\?source=simulation&incident_type=Flood$/, route => route.fulfill({ json: [] }));
    await mapSource.selectOption("simulation");
    await mapType.selectOption("Flood");
    await expect(page.getByText("No matching simulations.", { exact: true })).toBeVisible();
    await expect(incidentMarkers).toHaveCount(0);
    await expect(teamMarkers).toHaveCount(0);
    await expect(heatmap).toHaveCount(0);
    await mapSource.selectOption("");
    await mapType.selectOption("");
    await expect(teamMarkers.first()).toBeVisible();
    await expect(heatmap).toBeVisible();
  } finally {
    for (const id of [submittedId, simulationId, earthquakeId]) {
      expect((await context.request.delete("/api/incident/" + id)).status()).toBe(204);
    }
  }
});
