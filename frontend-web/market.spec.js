import { test, expect } from "./auth.fixture";

test("old sample listings stay hidden and posting opens the customer portal", async ({
  page,
}) => {
  await page.addInitScript(() =>
    localStorage.setItem(
      "dispatch-demo-v2",
      JSON.stringify({ loads: [{ id: "old", goods: "Old sample cargo" }] }),
    ),
  );
  await page.goto("/");
  await expect(
    page.getByRole("heading", { name: "Available loads" }),
  ).toBeVisible();
  await expect(page.locator(".card")).toHaveCount(0);
  await page.locator(".hero a").click();
  await expect(page.getByText("Old sample cargo")).toHaveCount(0);
  await expect(page.getByText("Log in to find loads")).toBeVisible();
  await page.goto("/");
  await page.locator(".hero button").click();
  await page.locator('[name="full_name"]').fill("Aisha");
  await page.locator('[name="email"]').fill("a@example.com");
  await page.locator('[name="password"]').fill("Fictional password");
  await page.locator(".auth-form .btn").click();
  await expect(page).toHaveURL("/dashboard/customer/personal/new");
});
