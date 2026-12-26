import test from "node:test";
import assert from "node:assert/strict";
import { client } from "../src/api.mjs";
import {
  activeBookings,
  feedPath,
  finishDraft,
  validatePhoto,
} from "../src/market.mjs";

test("only supported load filters reach the server", () => {
  assert.equal(feedPath({}), "/loads");
  assert.equal(
    feedPath({
      pickup_id: "a",
      destination_id: "b",
      pickup_date: "2030-02-01",
      category_id: "van",
      min_weight_kg: "15.5",
      max_weight_kg: "15.5",
      sort: "pickup_asc",
      carrier_id: "private",
    }),
    "/loads?pickup_id=a&destination_id=b&category_id=van&pickup_date=2030-02-01&min_weight_kg=15.5&max_weight_kg=15.5&sort=pickup_asc",
  );
  for (const fields of [
    { pickup_date: "2030-02-29" },
    { min_weight_kg: "1.2222" },
    { max_weight_kg: "0" },
    { min_weight_kg: "2", max_weight_kg: "1" },
  ])
    assert.throws(() => feedPath(fields));
});
test("only operational bookings are active", () => {
  const states = [
    "confirmed",
    "scheduled",
    "in_transit",
    "cancelled",
    "delivered",
  ];
  assert.deepEqual(
    activeBookings(states.map((status) => ({ status }))).map((r) => r.status),
    states.slice(0, 3),
  );
});
test("photo pixel and byte limits", () => {
  const image = { width: 4000, height: 3000, size: 5000000 };
  validatePhoto(image);
  for (const change of [
    { width: 4001 },
    { size: 5000001 },
    { size: 0 },
    { height: 0 },
  ])
    assert.throws(() => validatePhoto({ ...image, ...change }));
});
test("failed upload stops publication and resumes at the unconfirmed photo", async (t) => {
  const calls = [];
  const photos = ["a", "b"].map((key) => ({
    key,
    file: new File(["fixture"], "example.jpg", { type: "image/jpeg" }),
  }));
  t.mock.method(globalThis, "fetch", async (url, opts) => {
    calls.push(opts.headers["Idempotency-Key"]);
    assert.equal(opts.headers.Authorization, "Bearer demo");
    assert.equal(opts.headers["Content-Type"], undefined);
    assert.equal(opts.headers["X-Carrier-Id"], undefined);
    assert.equal(opts.body.get("file").name, "example.jpg");
    assert.equal(url, "https://example.invalid/api/v1/loads/draft/images");
    return Response.json({}, { status: calls.length === 2 ? 503 : 201 });
  });
  const args = {
    request: client("https://example.invalid/api/v1", "demo").request,
    id: "draft",
    photos,
    send: (path) => calls.push(path),
    alive: () => true,
    progress: (key) => (photos.find((p) => p.key === key).saved = true),
  };
  await assert.rejects(finishDraft(args), /Server error/);
  assert.deepEqual(calls, ["a", "b"]);
  await finishDraft(args);
  assert.deepEqual(calls, ["a", "b", "b", "/loads/draft/publish"]);
  await assert.rejects(finishDraft({ ...args, photos: Array(6) }), /five/);
});
test("leaving the form aborts remaining work before publish", async () => {
  await finishDraft({
    photos: [],
    id: "draft",
    alive: () => false,
    send: () => assert.fail("unexpected publication"),
  });
});
