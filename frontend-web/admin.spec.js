import { test, expect } from "./auth.fixture";
async function login(page, session, admin) {
  session.accounts.set("demo@example.com", {
    id: "test",
    full_name: "Demo User",
    email: "demo@example.com",
    roles: admin ? ["admin"] : ["customer"],
  });
  await page.goto("/dashboard/admin/personal/verifications");
  await page.getByLabel("Email address").fill("demo@example.com");
  await page.locator("#password").fill("Fictional test password");
  await page.getByRole("button", { name: "Log in" }).click();
}
test("a customer cannot open an administrative review", async ({
  page,
  sessionMock,
}) => {
  let requests = 0;
  await page.route("**/api/v1/admin/**", (route) => {
    requests++;
    return route.fulfill({ status: 403, json: {} });
  });
  await login(page, sessionMock, false);
  await expect(page.getByRole("alert")).toContainText("unavailable");
  expect(requests).toBe(0);
});
test("mobile admin queue requires a reason and filters decisions", async ({
  page,
  sessionMock,
}) => {
  await page.setViewportSize({ width: 375, height: 790 });
  let status = "pending";
  await page.route("**/api/v1/admin/**", (route) => {
    const request = route.request(),
      url = new URL(request.url());
    if (request.method() === "POST") {
      expect(request.headers()["idempotency-key"]).toBeTruthy();
      expect(request.postDataJSON()).toEqual({
        decision: "approved",
        reason: "Fictional review passed",
      });
      status = "approved";
      return route.fulfill({ json: { status } });
    }
    const items =
      url.pathname.endsWith("/verifications") &&
      url.searchParams.get("status") === status
        ? [
            {
              id: "fake",
              display_name: "Synthetic applicant",
              statement: "Fictional identity statement",
              subject_type: "transporter",
              status,
              submitted_at: "2030-01-01T00:00:00Z",
            },
          ]
        : [];
    return route.fulfill({ json: { items } });
  });
  await login(page, sessionMock, true);
  await page.getByRole("button", { name: "Approve", exact: true }).click();
  const confirm = page.getByRole("button", { name: "Confirm approval" });
  await expect(confirm).toBeDisabled();
  await page.getByLabel("Reason for approval").fill("Fictional review passed");
  await confirm.click();
  await expect(
    page.getByText("Decision recorded in the audit log."),
  ).toBeVisible();
  await page.getByLabel("Filter queue").selectOption("approved");
  await expect(page.getByText("Synthetic applicant")).toBeVisible();
  await expect(
    page.getByRole("button", { name: "Approve", exact: true }),
  ).toHaveCount(0);
  for (const name of [
    "Document review",
    "Load moderation",
    "Complaints & reports",
    "Audit log",
  ]) {
    await page.getByRole("link", { name, exact: true }).click();
    await expect(
      page.getByRole("heading", { name, exact: true }),
    ).toBeVisible();
    await expect(page.getByText("No matching records")).toBeVisible();
  }
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(
    375,
  );
});
