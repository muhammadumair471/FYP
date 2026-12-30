import { test, expect } from "./auth.fixture";
const root = "/dashboard/transporter/";
const load = {
  id: "shipment",
  pickup_id: "a",
  destination_id: "b",
  pickup_start: "2099-01-01T03:00:00Z",
  pickup_end: "2099-01-01T09:00:00Z",
  status: "open",
  weight_kg: "1200",
  category_id: "van",
  goods_category: "food",
  pickup_address: "Private address",
};
async function setup(page, session, view) {
  session.accounts.set("carrier@example.com", {
    id: "actor",
    email: "carrier@example.com",
    full_name: "Demo Carrier",
    personal_carrier_id: "solo",
    roles: ["transporter"],
  });
  session.grants = {
    global_roles: ["transporter"],
    memberships: [
      { company_id: "firm", roles: [], can_bid: true, carrier_id: "business" },
      {
        company_id: "other",
        roles: ["driver"],
        can_bid: false,
        carrier_id: "private",
      },
    ],
  };
  const state = {
    vehicles: [],
    requests: [],
    keys: [],
    fail: false,
    offers: [],
  };
  await page.route("**/api/v1/**", (route) => {
    const req = route.request(),
      url = new URL(req.url()),
      path = url.pathname.slice(7);
    const send = (json, status = 200) => route.fulfill({ json, status });
    if (path === "/locations")
      return send({
        items: [
          { id: "a", city: "Lahore" },
          { id: "b", city: "Faisalabad" },
        ],
      });
    if (path === "/vehicle-categories")
      return send({ items: [{ id: "van", label: "Mazda", status: "active" }] });
    if (
      path !== "/users/me/vehicles" &&
      !/^\/(loads|marketplace|offers|bookings)/.test(path)
    )
      return route.fallback();
    const carrier = req.headers()["x-carrier-id"];
    state.requests.push({
      path,
      carrier,
      params: Object.fromEntries(url.searchParams),
    });
    if (path === "/users/me/vehicles") {
      if (req.method() === "POST") {
        state.vehicles.push({
          ...req.postDataJSON(),
          id: "my-truck-" + state.vehicles.length,
        });
        return send(state.vehicles.at(-1), 201);
      }
      return send({ items: state.vehicles });
    }
    if (path === "/loads")
      return send({
        items: url.searchParams.has("cursor") ? [] : [load],
        next_cursor: url.searchParams.has("cursor") ? null : "more",
      });
    if (path === "/marketplace/loads/shipment") return send(load);
    if (path === "/loads/shipment/offers") {
      state.keys.push(req.headers()["idempotency-key"]);
      if (state.fail) return send({}, 503);
      state.offers = [
        {
          ...req.postDataJSON(),
          carrier_id: carrier,
          id: "quote",
          revision: 1,
          load_id: load.id,
          status: "submitted",
        },
      ];
      return send(state.offers[0], 201);
    }
    if (path === "/offers/quote/revisions") {
      const body = req.postDataJSON();
      if (body.expected_revision !== 1 || carrier !== "solo")
        return send({}, 409);
      state.offers = [
        { ...state.offers[0], ...body, id: "updated", revision: 2 },
      ];
      return send(state.offers[0], 201);
    }
    if (path === "/offers") return send({ items: state.offers });
    const booking = {
      id: "trip",
      carrier_id: carrier,
      load_id: load.id,
      terms: load,
      status: "scheduled",
      agreed_pkr: "1.25",
      arrangement: "unarranged",
      cancellation: "none",
    };
    if (path === "/bookings")
      return send({
        items: url.searchParams.get("status") === "scheduled" ? [booking] : [],
      });
    if (path === "/bookings/trip")
      return state.fail ? send({}, 403) : send(booking);
    if (path === "/bookings/trip/events")
      return send({
        items: [
          {
            id: "event",
            event: "scheduled",
            track: "progress",
            party: "carrier",
            created_at: load.pickup_start,
          },
        ],
      });
    return send({}, 404);
  });
  await page.goto(root + view);
  await page.getByLabel("Email address").fill("carrier@example.com");
  await page.locator("#password").fill("Fictional test password");
  await page.getByRole("button", { name: "Log in" }).click();
  return state;
}
test("personal discovery, filters and cursor", async ({
  page,
  sessionMock,
}) => {
  const state = await setup(page, sessionMock, "personal/loads");
  await page.getByLabel("Pickup city").selectOption("a");
  await page.getByLabel("Destination city").selectOption("b");
  await page.getByLabel("Vehicle category").selectOption("van");
  await page.getByLabel("Pickup date").fill("2099-01-01");
  await page.getByLabel("Minimum weight").fill("50");
  await page.getByLabel("Maximum weight").fill("20");
  await page.getByText("Apply filters").click();
  await expect(page.getByRole("alert")).toContainText("cannot exceed");
  await page.getByLabel("Maximum weight").fill("1500");
  await page.getByText("Apply filters").click();
  await expect
    .poll(() => state.requests.at(-1)?.params)
    .toMatchObject({
      pickup_id: "a",
      destination_id: "b",
      category_id: "van",
      pickup_date: "2099-01-01",
      min_weight_kg: "50",
      max_weight_kg: "1500",
    });
  await page.getByText("Next page").click();
  await expect(page.getByText(/No open loads/)).toBeVisible();
  expect(state.requests.at(-1).carrier).toBe("solo");
});
test("mobile company quote validation, retry and booking access", async ({
  page,
  sessionMock,
}) => {
  await page.setViewportSize({ width: 360, height: 800 });
  const state = await setup(page, sessionMock, "firm/overview");
  await page.getByText(/Details →/).click();
  await page.getByText("Make an offer").click();
  await page.getByLabel("Offer amount").fill("1.25");
  await expect(page.getByText("Private address")).toHaveCount(0);
  await page.getByLabel("Estimated pickup").fill("2099-01-01T14:00");
  await page.getByLabel("Estimated delivery").fill("2099-01-01T15:00");
  const submit = page.getByRole("button", { name: "Submit offer" });
  await submit.click();
  await expect(page.getByRole("alert")).toContainText("window");
  await page.getByLabel("Estimated pickup").fill("2099-01-01T10:00");
  state.fail = true;
  await submit.click();
  await expect(page.getByRole("alert")).toContainText("retry");
  state.fail = false;
  await submit.click();
  await expect(page.locator(".cp-state.submitted")).toBeVisible();
  expect(state.keys[0]).toBeTruthy();
  expect(state.keys[0]).toBe(state.keys[1]);
  expect(state.offers[0].estimated_pickup).toBe("2099-01-01T10:00:00+05:00");
  await page.getByText("View load").click();
  await expect(page.getByText(/already has an active offer/)).toBeVisible();
  await page.getByLabel("Transporter portal").getByText("Bookings").click();
  state.fail = true;
  await page.getByText(/Trip status/).click();
  await expect(page.getByRole("alert")).toContainText("Permission denied");
  state.fail = false;
  await page.getByText("Retry").click();
  await expect(page.locator(".cp-timeline")).toContainText("scheduled");
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(
    360,
  );
  expect(state.requests.every((r) => r.carrier === "business")).toBe(true);
  await page.goto(root + "other/bookings/trip/status");
  await expect(page.getByRole("alert")).toContainText("unavailable");
  expect(state.requests.some((r) => r.carrier === "private")).toBe(false);
});

test("Find loads uses the active carrier and allows quoting before vehicle registration", async ({
  page,
  sessionMock,
}) => {
  const state = await setup(page, sessionMock, "personal/offers");
  const find = page
    .getByRole("navigation", { name: "Main" })
    .getByText("Find loads");
  await page.waitForURL("**/personal/offers");
  await find.click();
  await expect(page).toHaveURL(root + "personal/loads");
  await page.getByText("Load #shipment").click();
  await expect(page.getByText(/quote without a vehicle/)).toBeVisible();
  await page.getByText("Make an offer").click();
  await page.getByLabel("Offer amount").fill("1.25");
  await page.getByLabel("Estimated pickup").fill("2099-01-01T10:00");
  await page.getByLabel("Estimated delivery").fill("2099-01-01T15:00");
  await page
    .getByLabel(/Requirements for the customer/)
    .fill("Loading team needed");
  const submit = page.getByRole("button", { name: "Submit offer" });
  expect(state.vehicles).toHaveLength(0);
  await expect(page.getByText("Add vehicle")).toHaveCount(0);
  await expect(submit).toBeEnabled();
  await expect(page.getByLabel("Offer amount")).toHaveValue("1.25");
  await submit.click();
  await expect(page.getByText("Awaiting customer approval")).toBeVisible();
  expect(state.offers[0].message).toBe("Loading team needed");
  await find.click();
  await expect(page.getByText("Load #shipment")).toBeVisible();
  await expect(page.getByText("Private address")).toHaveCount(0);
  expect(state.requests.at(-1).carrier).toBe("solo");
  await page.goto("/loads");
  await page.getByText("Company firm").click();
  await expect(page.getByText("Load #shipment")).toBeVisible();
  expect(state.requests.at(-1).carrier).toBe("business");
});

test("transporter sets a price and replaces the pending offer", async ({
  page,
  sessionMock,
}) => {
  const state = await setup(page, sessionMock, "personal/loads");
  await page.getByText("Quote a price").click();
  await page.getByLabel("Offer amount").fill("2.35");
  await page.getByLabel("Estimated pickup").fill("2099-01-01T10:00");
  await page.getByLabel("Estimated delivery").fill("2099-01-01T15:00");
  await page.getByRole("button", { name: "Submit offer" }).click();
  await expect(page.getByText("Awaiting customer approval")).toBeVisible();
  await page.getByText("Revise offer").click();
  await expect(page.getByLabel("Offer amount")).toHaveValue("2.35");
  await expect(page.getByLabel("Estimated pickup")).toHaveValue(
    "2099-01-01T10:00",
  );
  await page.getByLabel("Offer amount").fill("2.45");
  await page.getByText("Send revised offer").click();
  await expect(page.getByText("Awaiting customer approval")).toBeVisible();
  expect(state.offers[0]).toMatchObject({
    price_pkr: "2.45",
    expected_revision: 1,
  });
});

test("personal transporter saves separate truck profiles on a narrow screen", async ({
  page,
  sessionMock,
}) => {
  await page.setViewportSize({ width: 375, height: 800 });
  const state = await setup(page, sessionMock, "personal/overview");
  await page.getByText("Manage trucks").click();
  for (const [registration, body, length, capacity] of [
    ["TEST-01", "Box truck", "40", "1500"],
    ["TEST-02", "Custom open body", "18.5", "900"],
  ]) {
    await page.getByText("Add vehicle", { exact: true }).click();
    const form = page.getByRole("dialog");
    await form.getByLabel("Registration").fill(registration);
    await form.getByLabel("Category").selectOption("van");
    await form.getByLabel("Truck body type").fill(body);
    await form.getByLabel("Usable cargo length").fill(length);
    await form.getByLabel("Registered capacity").fill(capacity);
    await form.getByLabel("Current city").selectOption("a");
    await form.getByLabel("Available from").fill("2098-12-31");
    await form.getByLabel("Available until").fill("2099-01-02");
    await form.getByText("Save").click();
    await expect(page.getByText(registration)).toBeVisible();
  }
  expect(state.vehicles).toHaveLength(2);
  await expect(page.locator("main")).toContainText(
    "Box truck · 40 ft · 1500 kg",
  );
  await expect(page.locator("main")).toContainText(
    "Custom open body · 18.5 ft · 900 kg",
  );
});
