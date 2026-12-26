import { test, expect } from "./auth.fixture";

async function setup(page, session, role) {
  session.accounts.set("staff@example.com", {
    id: "user",
    full_name: "Demo staff",
    email: "staff@example.com",
    roles: ["customer"],
  });
  session.grants = {
    global_roles: ["customer"],
    memberships: [{ company_id: "firm", roles: [role] }],
  };
  const calls = [],
    company = {
      id: "firm",
      name: "Fictional Fleet",
      operating_areas: ["Lahore"],
      verification_status: "pending",
    };
  const trip = {
    id: "run",
    company_id: "firm",
    internal_job_id: "job",
    status: "planned",
    start_at: "2099-03-02T05:00:00Z",
    end_at: "2099-03-02T09:00:00Z",
  };
  const vehicle = {
    id: "truck",
    company_id: "firm",
    registration: "DEMO1",
    capacity_kg: "500",
    status: "available",
    category_id: "van",
    available_from: "2099-03-02",
    available_until: "2099-03-03",
  };
  const db = {
    vehicles: [
      vehicle,
      { ...vehicle, id: "small", registration: "Too small", capacity_kg: "10" },
    ],
    drivers: [
      {
        id: "d",
        company_id: "firm",
        display_name: "Demo driver",
        status: "available",
      },
    ],
    trips: [trip],
    jobs: [
      {
        id: "job",
        category_id: "van",
        weight_kg: "500",
        goods_type: "Demo job",
        status: "planned",
      },
    ],
    assignments: [],
    expenses: [],
    members: [
      {
        id: "m",
        company_id: "firm",
        user_id: "staff",
        is_dispatcher: true,
        status: "active",
      },
    ],
  };
  await page.route("**/api/v1/companies/**", (route) => {
    const req = route.request(),
      path = new URL(req.url()).pathname.split("/companies/")[1],
      body = req.postDataJSON();
    calls.push({
      path,
      body,
      method: req.method(),
      key: req.headers()["idempotency-key"],
    });
    const reply = (json) => route.fulfill({ json });
    if (path === "firm") return reply(company);
    if (path === "firm/trips/run") return reply(trip);
    if (path === "firm/trips/run/events")
      return reply({
        items: [{ id: "event", event: "planned", occurred_at: trip.start_at }],
      });
    if (path === "firm/trips/run/assignments") {
      trip.status = "assigned";
      db.assignments.push({
        ...body,
        id: "pair",
        trip_id: "run",
        status: "reserved",
      });
      return reply(db.assignments[0]);
    }
    if (path === "firm/trips/run/expenses") {
      db.expenses.push({
        ...body,
        id: "cost",
        submitted_by: "user",
        trip_id: "run",
        status: "pending",
      });
      return reply(db.expenses[0]);
    }
    if (path === "firm/fleet/profit")
      return reply({
        finalized_count: 0,
        incomplete_count: 1,
        profit_pkr: null,
      });
    if (path === "firm/members/m") return reply(body);
    return reply({ items: db[path.split("/")[1]] || [] });
  });
  await page.goto("/dashboard/" + role + "/firm/overview");
  await page.getByLabel("Email address").fill("staff@example.com");
  await page.locator("#password").fill("fictional password");
  await page.getByRole("button", { name: "Log in" }).click();
  return calls;
}
test("dispatcher can reserve and record costs but cannot manage a company", async ({
  page,
  sessionMock,
}) => {
  await page.setViewportSize({ width: 360, height: 800 });
  const calls = await setup(page, sessionMock, "dispatcher");
  await expect(page.locator(".fl-snapshot")).toContainText("2 / 2");
  await expect(page.getByText("Edit company")).toHaveCount(0);
  const nav = page.getByLabel("Fleet navigation");
  await expect(nav.getByText("Team members")).toHaveCount(0);
  await nav.getByText("Vehicles").click();
  await expect(page.getByText("DEMO1")).toBeVisible();
  await expect(page.getByText("Edit vehicle")).toHaveCount(0);
  await nav.getByText("Dispatch board").click();
  await page.getByText(/Details →/).click();
  await page.getByText("Assign resources").click();
  await expect(page.locator("select[name=vehicle_id] option")).toHaveCount(2);
  await page.locator("select[name=vehicle_id]").selectOption("truck");
  await page.locator("select[name=driver_id]").selectOption("d");
  await page.getByText("Confirm assignment").click();
  await expect(page.locator(".cp-state.assigned")).toBeVisible();
  const reservation = calls.find((c) => c.method === "POST");
  expect(reservation.body).toMatchObject({
    driver_id: "d",
    vehicle_id: "truck",
    start_at: "2099-03-02T05:00:00Z",
  });
  expect(reservation.key).toBeTruthy();
  await page.getByText("Add expense").click();
  await page.getByLabel("Category").selectOption("fuel");
  await page.getByLabel("Amount (PKR)").fill("1.25");
  await page.getByLabel("Expense date").fill("2099-03-02");
  await page.getByText("Save", { exact: true }).click();
  await expect(page.locator(".cp-state.pending")).toBeVisible();
  await expect(page.getByText("Review", { exact: true })).toHaveCount(0);
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(
    360,
  );
  for (const path of [
    "dispatcher/firm/members",
    "dispatcher/firm/profit",
    "owner/firm/overview",
    "dispatcher/other/trips",
  ]) {
    await page.goto("/dashboard/" + path);
    await expect(page.getByRole("alert")).toContainText("unavailable");
  }
  expect(calls.some((r) => /members|profit|other/.test(r.path))).toBeFalsy();
});
test("owner can edit permissions and unknown totals remain unknown", async ({
  page,
  sessionMock,
}) => {
  const calls = await setup(page, sessionMock, "owner");
  await expect(page.getByText("Edit company")).toBeVisible();
  const nav = page.getByLabel("Fleet navigation");
  await nav.getByText("Expenses").click();
  await page.getByText("Add expense").click();
  await page.locator("select[name=trip_id]").selectOption("run");
  await page.getByLabel("Category").selectOption("fuel");
  await page.getByLabel("Amount (PKR)").fill("1.25");
  await page.getByLabel("Expense date").fill("2099-03-02");
  await page.getByText("Save", { exact: true }).click();
  await expect(page.locator(".cp-state.pending")).toBeVisible();
  expect(calls.find((c) => c.method === "POST")?.path).toBe(
    "firm/trips/run/expenses",
  );
  await nav.getByText("Reports").click();
  await expect(page.locator(".fl-metrics dd").first()).toHaveText("Unknown");
  await nav.getByText("Team members").click();
  await page.getByText("Edit permissions").click();
  await page.getByRole("checkbox", { name: "Driver" }).check();
  await page.getByText("Save", { exact: true }).click();
  await expect
    .poll(() => calls.find((r) => r.method === "PATCH")?.body)
    .toEqual({
      is_owner: false,
      is_driver: true,
      is_dispatcher: true,
      can_bid: false,
    });
});
test("driver cannot enter either staff workspace", async ({
  page,
  sessionMock,
}) => {
  const calls = await setup(page, sessionMock, "driver");
  await expect(page.getByRole("alert")).toContainText("unavailable");
  for (const role of ["owner", "dispatcher"]) {
    await page.goto("/dashboard/" + role + "/firm/trips/run");
    await expect(page.getByRole("alert")).toContainText("unavailable");
  }
  expect(calls).toHaveLength(0);
});

test("owner exports only applied delivery dates and can retry failed downloads", async ({
  page,
  sessionMock,
}) => {
  await page.setViewportSize({ width: 360, height: 800 });
  await setup(page, sessionMock, "owner");
  let attempts = 0;
  await page.route("**/companies/firm/fleet/profit**", (route) => {
    const url = new URL(route.request().url());
    if (url.pathname.endsWith(".csv")) {
      expect(url.search).toBe("?from=2030-01-01&to=2030-01-31");
      expect(route.request().headers().authorization).toBeTruthy();
      if (++attempts === 1) return route.fulfill({ status: 403 });
      return route.fulfill({
        contentType: "text/csv",
        body: "trip_id,net_profit_pkr\r\ndemo,0.90",
      });
    }
    return route.fulfill({
      json: {
        finalized_count: 1,
        incomplete_count: 2,
        expenses_pkr: "0.35",
        profit_pkr: "0.90",
        revenue_pkr: "1.25",
        margin_percent: "72.00",
      },
    });
  });
  await page.getByLabel("Fleet navigation").getByText("Reports").click();
  await page.getByLabel("Delivered from").fill("2030-01-01");
  await page.getByLabel("Delivered through").fill("2030-01-31");
  await page.getByRole("button", { name: "Apply dates" }).click();
  await expect(
    page.getByRole("heading", { name: /2030-01-01 to 2030-01-31/ }),
  ).toBeVisible();
  const button = page.getByRole("button", { name: /Export finalized/ });
  await button.click();
  await expect(page.getByText(/CSV unavailable/)).toBeVisible();
  const download = page.waitForEvent("download");
  await button.focus();
  await page.keyboard.press("Enter");
  expect((await download).suggestedFilename()).toBe("fleet-profit-firm.csv");
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(
    360,
  );
});
test("operations remain usable when job and financial APIs fail", async ({
  page,
  sessionMock,
}) => {
  await setup(page, sessionMock, "owner");
  await expect(page.getByText("Edit company")).toBeVisible();
  await page.route("**/companies/firm/jobs**", (route) =>
    route.fulfill({ status: 503 }),
  );
  await page.route("**/companies/firm/fleet/profit**", (route) =>
    route.fulfill({ status: 503 }),
  );
  await page.getByRole("button", { name: "Refresh", exact: true }).click();
  await expect(
    page.getByRole("button", { name: "Retry", exact: true }),
  ).toHaveCount(2);
  await expect(page.getByText("Available trucks")).toBeVisible();
  await expect(page.getByText("Active trips")).toBeVisible();
  await expect(page.getByText("Edit company")).toBeVisible();
});

test("a failed trip profit request does not disable assignment", async ({
  page,
  sessionMock,
}) => {
  await setup(page, sessionMock, "owner");
  await page.route("**/companies/firm/trips/run/profit", (route) =>
    route.fulfill({ status: 503 }),
  );
  await page.getByLabel("Fleet navigation").getByText("Dispatch board").click();
  await page.getByText(/Details →/).click();
  await expect(
    page.getByRole("button", { name: "Retry", exact: true }),
  ).toBeVisible();
  await expect(
    page.getByRole("button", { name: "Assign resources" }),
  ).toBeEnabled();
});
