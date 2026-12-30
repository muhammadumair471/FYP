import { test, expect } from "./auth.fixture";
const root = "/dashboard/customer/personal";
const cities = [
  { id: "a", city: "Lahore", province: "Punjab" },
  { id: "b", city: "Faisalabad", province: "Punjab" },
];
const date = new Date(Date.now() + 86400000 * 3).toISOString().slice(0, 10);
const load = {
  id: "shipment",
  pickup_id: "a",
  destination_id: "b",
  weight_kg: "500",
  pickup_start: date + "T09:00:00+05:00",
  pickup_end: date + "T12:00:00+05:00",
  category_id: "truck",
  goods_type: "Fictional crates",
  status: "open",
};
const quote = {
  id: "quote",
  load_id: load.id,
  carrier_name: "Fictional Carrier",
  verification_status: "pending",
  estimated_pickup: load.pickup_start,
  estimated_delivery: load.pickup_end,
  price_pkr: "1.25",
  revision: 3,
  message: "Fictional quote",
  phone: "do-not-display",
  status: "submitted",
};
const booking = {
  id: "reservation",
  offer_id: quote.id,
  load_id: load.id,
  terms: quote,
  status: "confirmed",
  agreed_pkr: quote.price_pkr,
  cancellation: "none",
  arrangement: "unarranged",
};

async function start(page, mock, handler) {
  mock.accounts.set("portal@example.com", {
    id: "test",
    full_name: "Fictional Customer",
    roles: ["customer"],
    email: "portal@example.com",
  });
  await page.route("**/api/v1/**", async (route) => {
    const req = route.request(),
      url = new URL(req.url()),
      path = url.pathname.slice(7);
    if (
      path.startsWith("/auth/") ||
      ["/users/me", "/users/me/roles"].includes(path)
    )
      return route.fallback();
    const send = (json, status = 200) => route.fulfill({ json, status });
    if (req.method() === "POST")
      expect(req.headers()["idempotency-key"]).toBeTruthy();
    if (await handler(path, req, send)) return;
    if (path === "/locations") return send({ items: cities });
    if (path === "/vehicle-categories")
      return send({
        items: [{ id: "truck", label: "Mazda", status: "active" }],
      });
    if (path === "/loads/shipment") return send(load);
    if (path === "/loads/shipment/offers") return send({ items: [quote] });
    if (path === "/bookings/reservation") return send(booking);
    if (path === "/offers/quote") return send(quote);
    return send({ items: [] });
  });
  await page.goto("/login");
  await page.getByLabel("Email address").fill("portal@example.com");
  await page.locator("#password").fill("Fictional credentials");
  await page.locator(".auth-form .btn").click();
  await page.waitForURL("**/dashboard");
}
test("create shipment validates window and retries a failed photo without repeating the draft", async ({
  page,
  sessionMock,
}) => {
  const writes = [];
  await start(page, sessionMock, async (path, req, send) => {
    if (req.method() !== "POST") return false;
    writes.push([path, req.headers()["idempotency-key"]]);
    if (path === "/loads")
      expect(req.postDataJSON().pickup_start).toBe(date + "T09:00+05:00");
    await send(load, writes.length === 2 ? 503 : 201);
    return true;
  });
  await page.setViewportSize({ width: 375, height: 812 });
  await page.goto(root + "/new");
  const field = (k) => page.locator('[name="' + k + '"]');
  for (const [k, v] of Object.entries({
    pickup_id: "a",
    destination_id: "b",
    goods_category: "general",
    category_id: "truck",
  }))
    await field(k).selectOption(v);
  for (const [k, v] of Object.entries({
    pickup_address: "Fictional A",
    destination_address: "Fictional B",
    pickup_start: date + "T09:00",
    pickup_end: date + "T08:00",
    weight_kg: "500",
    goods_type: "Demo crates",
  }))
    await field(k).fill(v);
  const publish = page.getByText("Publish shipment");
  await publish.click();
  await expect(page.getByRole("alert")).toContainText("future pickup");
  await field("pickup_end").fill(date + "T12:00");
  await field("photos").setInputFiles({
    name: "invalid.png",
    mimeType: "image/png",
    buffer: Buffer.from("invalid"),
  });
  await publish.click();
  await expect(page.getByRole("alert")).toContainText("could not be read");
  expect(writes).toHaveLength(0);
  await field("photos").setInputFiles({
    name: "demo.png",
    mimeType: "image/png",
    buffer: await page.screenshot({
      clip: { x: 0, y: 0, width: 24, height: 24 },
    }),
  });
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(
    375,
  );
  await publish.click();
  await page.getByText("Retry remaining steps").click();
  await expect(page.getByText("Shipment details")).toBeVisible();
  expect(writes.map((w) => w[0])).toEqual([
    "/loads",
    "/loads/shipment/images",
    "/loads/shipment/images",
    "/loads/shipment/publish",
  ]);
  expect(writes[1][1]).toBe(writes[2][1]);
});
test("private comparison confirms exact terms and shows booking progress", async ({
  page,
  sessionMock,
}) => {
  let accepts = 0;
  await start(page, sessionMock, async (path, req, send) => {
    if (path === "/users/me/loads") {
      await send({ items: [load] });
      return true;
    }
    if (path === "/offers/quote/accept") {
      accepts++;
      expect(req.postDataJSON()).toEqual({
        load_id: "shipment",
        expected_revision: 3,
        expected_price_pkr: "1.25",
      });
      await send(booking, 201);
      return true;
    }
    if (path.endsWith("/events")) {
      await send({
        items: [
          {
            id: "e",
            party: "customer",
            track: "progress",
            event: "confirmed",
            created_at: load.pickup_start,
          },
        ],
      });
      return true;
    }
  });
  await page.goto(root + "/loads");
  await page.getByText("Review offers").click();
  await expect(page.getByText(/Company verification/)).toContainText("pending");
  await expect(page.locator("body")).not.toContainText("do-not-display");
  await page.getByText("Approve offer").click();
  await page.getByText("Go back").click();
  expect(accepts).toBe(0);
  await page.getByText("Approve offer").click();
  await expect(page.getByRole("dialog")).toContainText("PKR 1.25");
  await expect(page.getByRole("dialog")).toContainText("Delivery");
  await page.getByText("Confirm approval").click();
  await page.getByText("Trip status").click();
  await expect(page.locator(".cp-timeline")).toContainText("confirmed");
  expect(accepts).toBe(1);
});
test("load cancellation requires confirmation and a reason", async ({
  page,
  sessionMock,
}) => {
  let count = 0;
  await start(page, sessionMock, async (path, req, send) => {
    if (path.endsWith("/cancel")) {
      count++;
      expect(req.postDataJSON()).toEqual({ reason: "Fictional change" });
      await send({ status: "cancelled" });
      return true;
    }
  });
  await page.goto(root + "/loads/shipment");
  await page.getByText("Cancel shipment").click();
  await page.keyboard.press("Escape");
  expect(count).toBe(0);
  await page.getByText("Cancel shipment").click();
  await page.getByLabel("Reason").fill("Fictional change");
  await page.getByText("Confirm cancellation").click();
  await expect(page).toHaveURL(root + "/loads");
  expect(count).toBe(1);
});

test("road preview validates provider geometry and survives service failures", async ({
  page,
  sessionMock,
}) => {
  await page.setViewportSize({ width: 360, height: 800 });
  let attempts = 0;
  await start(page, sessionMock, (path, req, send) => {
    if (path !== "/routes/estimate") return false;
    expect(req.postDataJSON()).toEqual({
      origin: { location_id: "a" },
      destination: { location_id: "b" },
      geometry: true,
    });
    attempts++;
    // Entire provider response is synthetic.
    const json = {
      status: "available",
      provider: "osrm",
      city_level: true,
      distance_m: 1234,
      duration_s: 600,
      geometry: {
        type: "LineString",
        coordinates: [
          [74, 31],
          [73, attempts === 2 ? 95 : 31.5],
          [72, 32],
        ],
      },
    };
    send(json, attempts === 1 ? 503 : 200);
    return true;
  });
  await page.goto(root + "/loads/shipment");
  const toggle = page.getByRole("button", { name: "Show road route" });
  await toggle.focus();
  await page.keyboard.press("Enter");
  const graph = page.getByRole("img", { name: /OSRM road/ });
  const retry = page.getByRole("button", { name: "Retry route" });
  await expect(retry).toBeVisible();
  await expect(graph).toHaveCount(0);
  await expect(page.getByText("Fictional crates")).toBeVisible();
  await retry.click();
  await expect.poll(() => attempts).toBe(2);
  await expect(retry).toBeVisible();
  await expect(graph).toHaveCount(0);
  await retry.click();
  await expect(graph).toBeVisible();
  await expect(page.getByText(/Estimated road route/)).toContainText("1.23 km");
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(
    360,
  );
  await page.getByRole("button", { name: "Hide route" }).click();
  await expect(graph).toHaveCount(0);
});
test("invalid coordinates never reach routing", async ({
  page,
  sessionMock,
}) => {
  let requests = 0;
  await start(page, sessionMock, (path, req, send) => {
    if (path === "/routes/estimate") requests++;
    if (path !== "/loads/shipment") return false;
    send({ ...load, pickup_coordinates: { lat: 91, lon: 74 } });
    return true;
  });
  await page.goto(root + "/loads/shipment");
  await expect(page.getByText(/Road map unavailable/)).toBeVisible();
  await expect(
    page.getByRole("button", { name: "Show road route" }),
  ).toHaveCount(0);
  expect(requests).toBe(0);
});
