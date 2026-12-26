import test from "node:test";
import assert from "node:assert/strict";
import {
  client,
  endpoint,
  shipment,
  quote,
  scopes,
  writer,
  pkt,
} from "../src/api.mjs";
const day = new Date(Date.now() + 3 * 86400000).toISOString().slice(0, 10);
const f = {
  start: day + " 09:00",
  end: day + " 11:00",
  weight: "1200.1",
  goods_category: "general",
  goods_type: "Fictional cargo",
  category_id: "v",
  pickup_id: "1",
  destination_id: "2",
  pickup_address: "Demo A",
  destination_address: "Demo B",
};
test("production requires HTTPS and a fixed API path", () => {
  assert.throws(() => endpoint("http://10.0.2.2:8000/api/v1", false));
  assert.equal(
    endpoint("http://10.0.2.2:8000/api/v1/", true),
    "http://10.0.2.2:8000/api/v1",
  );
  assert.throws(() => endpoint("https://a:b@example.com/api/v1", true));
});
test("PKT windows and registered weight validation", () => {
  assert.throws(() => pkt("2026-02-30 11:00"));
  assert.throws(() => shipment({ ...f, weight: "0" }));
  assert.throws(() => shipment({ ...f, end: f.start }));
  assert.equal(shipment(f).pickup_start, day + "T09:00:00+05:00");
});
test("fictional PKR quote respects exclusive end", () => {
  const load = shipment(f);
  const input = { price: "1.25", start: f.start, end: day + " 18:00" };
  assert.equal(quote(input, load).price_pkr, "1.25");
  assert.throws(() => quote({ ...input, price: "0" }, load));
  assert.throws(() => quote({ ...input, start: f.end }, load));
});
test("role and active company mandate required", () => {
  const grants = {
    global_roles: ["customer", "transporter"],
    memberships: [
      { company_id: "company", carrier_id: "firm", can_bid: true },
      { company_id: "other", carrier_id: "private", can_bid: false },
    ],
  };
  assert.deepEqual(
    scopes({ personal_carrier_id: "solo" }, grants, []).map((s) => s.carrier),
    [null, "solo", "firm"],
  );
  assert.equal(scopes({}, { ...grants, global_roles: [] }, []).length, 0);
});
test("unchanged retries reuse a UUID only in the same scope", () => {
  const send = writer(
    (p, args) => args.key,
    () => crypto.randomUUID(),
  );
  const key = send("/offers", { amount: 1 }, "a");
  assert.equal(key, send("/offers", { amount: 1 }, "a"));
  assert.notEqual(key, send("/offers", { amount: 1 }, "b"));
  assert.notEqual(key, send("/offers", { amount: 2 }, "a"));
});
test("cursor reads retain carrier and omit cookies, 401 clears session", async (t) => {
  let expired = false;
  const api = client(
    "https://example.invalid/api/v1",
    "demo",
    () => (expired = true),
  );
  const mock = t.mock.method(globalThis, "fetch", async (url) =>
    Response.json({
      items: [{ carrier_id: "a" }],
      next_cursor: url.includes("cursor") ? null : "a+b",
    }),
  );
  assert.equal(
    (await api.list("/offers?status=submitted", undefined, "a")).length,
    2,
  );
  const [url, args] = mock.mock.calls[1].arguments;
  assert.match(url, /cursor=a%2Bb/);
  assert.equal(args.credentials, "omit");
  assert.equal(args.headers["X-Carrier-Id"], "a");
  await assert.rejects(api.list("/offers", undefined, "b"), /mismatch/);
  mock.mock.mockImplementation(async () => new Response(null, { status: 401 }));
  await assert.rejects(api.request("/users/me"));
  assert.ok(expired);
});
