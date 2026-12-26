import { test, expect } from "@playwright/test";
import { date } from "./src/market";
test("search and book freight", async ({ page: p }) => {
  const click = (t) => p.getByText(t, { exact: true }).first().click();
  const fill = (k, v) => p.locator('[name="' + k + '"]').fill(v);
  const dialog = p.locator("dialog");
  const submit = () => dialog.locator("form .btn").click();
  const logout = async (name) => {
    await click(name);
    await click("Log out");
  };
  await p.goto("/");
  await p.getByText("Latest loads").waitFor();
  await p.evaluate(() => document.fonts.ready);
  await p.screenshot({ path: "test-results/home.jpg" });
  await p.setViewportSize({ width: 390, height: 844 });
  await p.screenshot({ path: "test-results/phone.jpg" });
  expect(await p.evaluate(() => document.documentElement.scrollWidth)).toBe(
    390,
  );
  await fill("from", "Islamabad");
  await click("Search loads");
  await expect(p.locator(".card")).toHaveCount(1);
  await p.goto("/");
  await p.locator(".hero button").click();
  await fill("name", "Aisha");
  await fill("email", "a@example.com");
  await submit();
  for (const [k, v] of Object.entries({
    from: "Quetta",
    to: "Lahore",
    kg: "4000",
    date: date(2),
    goods: "Rice",
    budget: "50000",
  }))
    await dialog.locator('[name="' + k + '"]').fill(v);
  await submit();
  await logout("Aisha");
  await click("Sign up");
  await fill("name", "Ali");
  await fill("email", "b@example.com");
  await dialog.locator("select").selectOption("Transporter");
  await submit();
  await p.locator(".card").first().click();
  await fill("price", "47000");
  await submit();
  await expect(dialog).toContainText("Offer submitted");
  await p.keyboard.press("Escape");
  await logout("Ali");
  await click("Log in");
  await fill("email", "a@example.com");
  await submit();
  await p.goto("/dashboard");
  await p.locator(".card").first().click();
  await click("Accept");
  await expect(dialog).toContainText("Booking confirmed");
  await p.reload();
  await expect(p.locator(".card")).toContainText("Booked");
  await p.goto("/loads");
  await expect(p.getByText("Rice", { exact: false })).toHaveCount(0);
});
