import { expect, test } from "@playwright/test";

test("a first-time visitor can create a citizen account from the sign-in page", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("link", { name: "Create account" }).click();
  await expect(page.getByRole("heading", { name: "Create a citizen account" })).toBeVisible();
  await page.getByLabel("Email").fill("new-citizen-" + Date.now() + "@example.org");
  await page.getByLabel("Password (at least 12 characters)", { exact: true }).fill("Fictional-password-902");
  await page.getByLabel("Confirm password").fill("Fictional-password-903");
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page.getByRole("alert").filter({ hasText: "The passwords do not match." })).toBeVisible();
  await page.getByLabel("Confirm password").fill("Fictional-password-902");
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page).toHaveURL(/\/incidents$/);
  await expect(page.getByRole("link", { name: "Report incident" })).toBeVisible();
  await expect(page.getByRole("link", { name: "Administration" })).toHaveCount(0);
  await expect(page.getByLabel("Incident type", { exact: true })).toBeVisible();
  await expect(page.getByLabel("Incident source")).toHaveCount(0);
});

test("operator reports and analyzes an incident, confirms a team, and resolves it", async ({ page }) => {
  await page.route("https://tile.openstreetmap.org/**", route => route.abort());
  await page.goto("/");
  await page.getByLabel("Email").fill("operator@resqai.local");
  await page.getByLabel("Password").fill("ResQAI-demo-2026");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByRole("heading", { name: "Emergency operations" })).toBeVisible();
  await expect(page.getByText("Live updates", { exact: true })).toBeVisible();
  await page.getByRole("link", { name: "Report incident" }).click();
  await page.getByLabel("Title").fill("Playwright warehouse fire");
  await page.getByLabel("Location name").fill("Pune");
  await page.getByLabel("Description").fill("Fire and smoke were reported inside a warehouse.");
  await page.getByLabel("Latitude").fill("18.52");
  await page.getByLabel("Longitude").fill("73.86");
  await page.getByRole("button", { name: "Submit incident" }).click();
  await expect(page.getByRole("heading", { name: "Playwright warehouse fire" })).toBeVisible();
  await page.getByRole("button", { name: "Run analysis", exact: true }).click();
  await expect(page.getByText("Assessment source · rules")).toBeVisible();
  const teams = page.getByLabel("Available teams");
  await teams.selectOption({ label: "Fire Truck 02 · recommended" });
  await page.getByRole("button", { name: "Confirm assignment" }).click();
  await expect(page.getByText("Fire Truck 02 · Assigned", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Mark resolved" }).click();
  await expect(page.getByText("Fire Truck 02 · Released", { exact: true })).toBeVisible();
});

test("simulator records five agent stages and renders the incident map", async ({ page }) => {
  await page.route("https://tile.openstreetmap.org/**", route => route.abort());
  await page.goto("/");
  await page.getByLabel("Email").fill("operator@resqai.local");
  await page.getByLabel("Password").fill("ResQAI-demo-2026");
  await page.getByRole("button", { name: "Sign in" }).click();
  await page.getByRole("button", { name: "Run simulation" }).click();
  await page.getByLabel("Scenario").selectOption("Earthquake");
  await page.getByRole("button", { name: "Create simulation" }).click();
  await expect(page.getByRole("heading", { name: "Earthquake damage" })).toBeVisible();
  await expect(page.getByText("report generator", { exact: true })).toBeVisible();
  await expect(page.getByLabel("Incident and team location map")).toBeVisible();
  await page.getByRole("button", { name: "Show heatmap" }).click();
  await expect(page.locator(".leaflet-heatmap-layer")).toBeVisible();
});
