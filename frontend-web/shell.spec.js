import { test, expect } from "@playwright/test";
for (const width of [360, 768, 1366]) {
  test("navigation at " + width + "px", async ({ page }) => {
    await page.setViewportSize({ width, height: 850 });
    await page.goto("/");
    const menu = page.getByRole("button", { name: "Menu", exact: true });
    const nav = page.getByRole("navigation", { name: "Main" });
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    await page.evaluate(() => document.fonts.ready);
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth),
    ).toBe(width);
    if (width < 1001) {
      await expect(nav).toBeHidden();
      await menu.click();
      await expect(menu).toHaveAttribute("aria-expanded", "true");
      await page.keyboard.press("Tab");
      await expect(nav.getByRole("link", { name: "Home" })).toBeFocused();
      await page.keyboard.press("Escape");
      await expect(menu).toBeFocused();
      await expect(nav).toBeHidden();
      await menu.click();
    } else await expect(menu).toBeHidden();
    await nav.getByRole("link", { name: "Find loads" }).click();
    await expect(page).toHaveURL(/\/loads$/);
    if (width < 1001) {
      await expect(nav).toBeHidden();
      await menu.click();
    }
    await expect(nav.getByRole("link", { name: "Find loads" })).toHaveAttribute(
      "aria-current",
      "page",
    );
    await nav.getByRole("button", { name: "How it works" }).click();
    await expect(page.getByRole("dialog")).toBeVisible();
    await page.keyboard.press("Escape");
    await page.goto("/dashboard");
    await expect(page).toHaveURL("/login");
  });
}
