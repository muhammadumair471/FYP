import test from "node:test";
import assert from "node:assert/strict";
import { client, writer } from "../src/api.mjs";
import { acceptOffer, readScreen } from "../src/market.mjs";

// Fictional data. Exercise the same screen loaders used in the Expo app.
const offer = {
  id: "q", load_id: "l", carrier_id: "firm", revision: 3, price_pkr: "1.25",
};
const booking = {
  id: "b", offer_id: "q", load_id: "l", carrier_id: "firm", status: "confirmed",
};

function scenario(t, responses) {
  const calls = [];
  t.mock.method(globalThis, "fetch", async (url, options) => {
    const path = url.split("/api/v1")[1];
    calls.push({ path, ...options });
    assert.ok(Object.hasOwn(responses, path), path);
    const row = responses[path];
    return Response.json(Array.isArray(row) ? { items: row } : row);
  });
  return { calls, api: client("https://example.invalid/api/v1", "demo") };
}

test("customer reviews offers and sends the displayed revision before tracking delivery", async (t) => {
  const { calls, api } = scenario(t, {
    "/loads/l": { id: "l", status: "published" },
    "/loads/l/offers?limit=100": [offer],
    "/loads/l/images?limit=100": [],
    "/offers/q/accept": booking,
    "/bookings/b": { ...booking, status: "delivered" },
    "/bookings/b/events?limit=100": [{ event: "delivered" }],
  });
  const load = await readScreen({ name: "load", api, row: { id: "l" } });
  const send = writer(api.request, () => crypto.randomUUID());
  const row = await acceptOffer(send, load.offers[0]);
  assert.equal(row.id, "b");
  const action = calls.at(-1);
  assert.equal(action.method, "POST");
  assert.ok(action.headers["Idempotency-Key"]);
  assert.deepEqual(JSON.parse(action.body), {
    load_id: "l", expected_revision: 3, expected_price_pkr: "1.25",
  });
  const trip = await readScreen({ name: "trip", api, row });
  assert.equal(trip.booking.status, "delivered");
  assert.equal(trip.events[0].event, "delivered");
  assert.ok(calls.every((c) => !c.headers["X-Carrier-Id"]));
});

test("transporter reads public load, own offer and matching company booking", async (t) => {
  const { calls, api } = scenario(t, {
    "/marketplace/loads/l": { id: "l" },
    "/offers?load_id=l&status=submitted&limit=100": [offer],
    "/bookings/b": booking,
    "/offers/q": offer,
  });
  const scope = { api, carrier: "firm" };
  const load = await readScreen({ ...scope, name: "load", row: { id: "l" } });
  assert.deepEqual(load.photos, []);
  assert.deepEqual(load.offers, [offer]);
  const details = await readScreen({ ...scope, name: "booking", row: booking });
  assert.deepEqual(details.offer, offer);
  assert.ok(calls.every((c) => c.headers["X-Carrier-Id"] === "firm"));
  await assert.rejects(
    readScreen({ api, carrier: "other", name: "trip", row: booking }),
    /Booking unavailable/,
  );
  assert.equal(calls.at(-1).path, "/bookings/b");
});

test("oversized JSON and oversized photos give distinct feedback", async (t) => {
  t.mock.method(globalThis, "fetch", async () => new Response(null, { status: 413 }));
  const api = client("https://example.invalid/api/v1", "demo");
  await assert.rejects(api.request("/loads", { body: {} }), /Request is too large/);
  await assert.rejects(api.request("/loads/l/images", { body: new FormData() }), /Photo exceeds/);
});
