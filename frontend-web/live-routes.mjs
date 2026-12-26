// Run only through scripts.test_auth --live-routes. Scratch tokens arrive on stdin.
import { chromium, expect } from "@playwright/test";
import { text } from "node:stream/consumers";
const { port, checks } = JSON.parse(await text(process.stdin));
const browser = await chromium.launch({ channel: "msedge" });
try {
  let failed = 0;
  for (const [label, token, path] of checks) {
    const page = await browser.newPage({
      viewport: { width: 390, height: 844 },
    });
    try {
      // Reuse the genuine scratch login. Route every subsequent API call to that database.
      await page.route("**/api/v1/**", async (route) => {
        const url = new URL(route.request().url());
        if (url.pathname === "/api/v1/auth/login")
          return route.fulfill({
            json: {
              access_token: token,
              expires_in: 900,
              csrf_token: "scratch",
            },
          });
        return route.fulfill({
          response: await route.fetch({
            url: "http://127.0.0.1:" + port + url.pathname + url.search,
            maxRedirects: 0,
          }),
        });
      });
      await page.goto("http://localhost:5173" + path);
      await page.getByLabel("Email address").fill("fictional@example.com");
      await page.locator("#password").fill("Fictional scratch login");
      await page.getByRole("button", { name: "Log in" }).click();
      const show = page.getByRole("button", { name: "Show road route" });
      await show.waitFor({ timeout: 10000 });
      const response = page.waitForResponse(
        (r) =>
          r.url().endsWith("/routes/estimate") &&
          r.request().method() === "POST",
        { timeout: 20000 },
      );
      await show.click();
      const result = await (await response).json();
      expect(result.status, result.reason).toBe("available");
      expect(result.city_level).toBe(true);
      expect(result.distance_m).toBeGreaterThan(0);
      const map = page.getByRole("img", { name: /OSRM road/ });
      await expect(map).toBeVisible();
      expect(
        await map.locator("polyline").evaluate((el) => el.points.numberOfItems),
      ).toBe(result.geometry.coordinates.length);
      await expect(map.locator("circle")).toHaveCount(2);
      console.log(
        label,
        result.distance_m,
        "m",
        result.duration_s,
        "s",
        result.geometry.coordinates.length,
        "points",
        result.cached ? "cached" : "live",
      );
    } catch (error) {
      console.error(label, error.message.slice(0, 350));
      failed++;
    } finally {
      await page.close();
    }
  }
  if (failed) process.exitCode = 1;
} finally {
  await browser.close();
}
