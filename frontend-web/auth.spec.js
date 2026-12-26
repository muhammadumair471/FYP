import { test, expect } from "./auth.fixture";

test("failed server logout clears local access and warns the user", async ({
  page,
  sessionMock,
}) => {
  await login(page, sessionMock);
  const menu = page.getByRole("button", { name: /Profile menu/ });
  await menu.click();
  await page.keyboard.press("Escape");
  await expect(menu).toBeFocused();
  await menu.click();
  sessionMock.offline = true;
  await page.getByText("Log out").click();
  await expect(page.getByRole("alert")).toContainText("could not be confirmed");
  expect(
    await page.evaluate(() => sessionStorage.getItem("dispatch.csrf")),
  ).toBeNull();
  await page.goto("/profile");
  await expect(page).toHaveURL("/login");
});

async function login(page, session) {
  session.accounts.set("demo@example.com", {
    id: "mock",
    email: "demo@example.com",
    full_name: "Demo User",
    roles: ["customer"],
  });
  await page.goto("/profile");
  await page.getByLabel("Email address").fill("demo@example.com");
  await page.locator("#password").fill("Fictional test password");
  await page.getByRole("button", { name: "Log in" }).click();
}
test("protected destination, rotation and expired session", async ({
  page,
  sessionMock,
}) => {
  await login(page, sessionMock);
  await expect(page.getByRole("heading", { name: "My profile" })).toBeVisible();
  await page.reload();
  await expect(page.getByText("demo@example.com")).toBeVisible();
  expect(sessionMock.rotate).toBe(1);
  sessionMock.deny = true;
  await page.getByText("Refresh roles").click();
  await expect(page.getByText("demo@example.com")).toBeVisible();
  expect(sessionMock.rotate).toBe(2);
  expect(
    await page.evaluate(() => JSON.stringify([localStorage, sessionStorage])),
  ).not.toContain("fake-bearer");
  await page.goto("/dashboard/admin/personal/roles");
  await expect(page.getByRole("alert")).toContainText("unavailable");
  sessionMock.expired = true;
  await page.reload();
  await expect(page).toHaveURL("/login");
  await expect(page.getByRole("alert")).toContainText("expired");
});
test("all roles, company scope, profile retry and mobile logout", async ({
  page,
  sessionMock,
}) => {
  await page.setViewportSize({ width: 360, height: 800 });
  sessionMock.offline = true;
  sessionMock.grants = {
    global_roles: ["customer", "transporter", "admin"],
    memberships: [
      { company_id: "firm", roles: ["owner", "driver", "dispatcher"] },
    ],
  };
  await login(page, sessionMock);
  await expect(page.getByRole("alert")).toContainText("profile");
  sessionMock.offline = false;
  await page.getByText("Retry").click();
  const nav = page.getByLabel("Workspace navigation");
  for (const role of [
    "Fleet owner",
    "Customer",
    "Transporter",
    "Dispatcher",
    "Driver",
    "Admin",
  ])
    await expect(nav.getByText(role, { exact: true })).toBeVisible();
  await nav.getByText("My assignments").click();
  await expect(page.getByText("No records yet")).toBeVisible();
  await expect(page).toHaveURL(/driver\/firm\/my-assignments$/);
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(
    360,
  );
  await page.getByRole("button", { name: /Profile menu/ }).click();
  await page.getByText("Log out").click();
  await expect(page).toHaveURL("/login");
  await page.goBack();
  await expect(page.locator(".workspace")).toHaveCount(0);
});
test("wrong password and registration validation", async ({ page }) => {
  await page.goto("/login");
  await page.getByLabel("Email address").fill("missing@example.com");
  await page.locator("#password").fill("invalid");
  await page.getByRole("button", { name: "Log in" }).click();
  await expect(page.getByRole("alert")).toContainText("incorrect");
  await page.getByText("Create an account").click();
  await page.getByLabel("Full name").fill("Fictional");
  await page.getByLabel("Email address").fill("fictional@example.com");
  await page.locator("#password").fill("aaaaaaaaaaaa");
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page.getByRole("alert")).toContainText("different");
});
