import { test, expect } from "./auth.fixture";
test("personal and company inboxes stay separate on mobile", async ({
  page,
  sessionMock,
}) => {
  await page.setViewportSize({ width: 375, height: 780 });
  sessionMock.accounts.set("demo@example.com", {
    id: "mock",
    full_name: "Demo User",
    email: "demo@example.com",
    roles: ["customer"],
  });
  sessionMock.grants = {
    global_roles: ["customer"],
    memberships: [{ company_id: "firm", roles: ["driver"] }],
  };
  let read = false;
  await page.route("**/api/v1/notifications**/**", async (route) => {
    const url = new URL(route.request().url());
    if (url.pathname.endsWith("/read")) {
      expect(route.request().headers()["idempotency-key"]).toBeTruthy();
      read = true;
      return route.fulfill({ json: {} });
    }
    return route.fulfill({
      json: {
        unread_count: url.searchParams.has("company_id") ? 0 : read ? 0 : 1,
      },
    });
  });
  await page.route("**/api/v1/notifications?*", (route) =>
    route.fulfill({
      json: {
        items: new URL(route.request().url()).searchParams.has("company_id")
          ? []
          : [
              {
                id: "demo",
                message: "Demo offer received",
                created_at: "2031-01-01T00:00:00Z",
                read_at: read ? "2031-01-02T00:00:00Z" : null,
              },
            ],
      },
    }),
  );
  await page.goto("/profile");
  await page.getByLabel("Email address").fill("demo@example.com");
  await page.locator("#password").fill("Fictional test password");
  await page.getByRole("button", { name: "Log in" }).click();
  await page.getByRole("button", { name: "Notifications, 1 unread" }).click();
  await page.getByRole("button", { name: "Mark as read" }).click();
  await expect(page.getByText("Read", { exact: true })).toBeVisible();
  await page.getByLabel("Inbox", { exact: true }).selectOption("firm");
  await expect(page.getByText("No notifications yet.")).toBeVisible();
  await expect(page.getByText("Demo offer received")).toHaveCount(0);
  await page.keyboard.press("Escape");
  await expect(page.getByRole("dialog")).toHaveCount(0);
});
