import { pkt } from "./api.mjs";
export function feedPath(fields) {
  const query = [];
  for (const key of [
    "pickup_id",
    "destination_id",
    "category_id",
    "pickup_date",
    "min_weight_kg",
    "max_weight_kg",
    "sort",
  ]) {
    const value = fields[key]?.trim();
    if (!value) continue;
    if (key === "pickup_date") pkt(value + " 00:00");
    if (
      key.endsWith("_kg") &&
      (!/^\d{1,9}(\.\d{1,3})?$/.test(value) || Number(value) <= 0)
    )
      throw Error(
        "Weight limits must be positive, with up to three decimal places.",
      );
    query.push(key + "=" + encodeURIComponent(value));
  }
  if (
    fields.max_weight_kg?.trim() &&
    Number(fields.min_weight_kg) > Number(fields.max_weight_kg)
  )
    throw Error("Minimum weight exceeds maximum weight.");
  return "/loads" + (query.length ? "?" + query.join("&") : "");
}
export function activeBookings(rows) {
  return rows.filter((r) =>
    ["confirmed", "scheduled", "in_transit"].includes(r.status),
  );
}
export function validatePhoto({ width, height, size }) {
  if (!(
    width > 0 &&
    height > 0 &&
    width * height <= 12000000 &&
    size > 0 &&
    size <= 5000000
  ))
    throw Error(
      "Choose a smaller photo. The processed image must be at most 5 MB and 12 megapixels.",
    );
}
export async function finishDraft({
  request,
  send,
  id,
  photos,
  progress,
  alive,
}) {
  if (photos.length > 5) throw Error("Choose up to five photos.");
  const path = "/loads/" + id;
  for (const photo of photos) {
    if (!alive()) return;
    if (photo.saved) continue;
    const body = new FormData();
    body.append("file", photo.file);
    await request(path + "/images", { key: photo.key, body });
    progress(photo.key);
  }
  if (alive()) return send(path + "/publish");
}

export function acceptOffer(send, offer) {
  return send("/offers/" + offer.id + "/accept", {
    load_id: offer.load_id,
    expected_revision: offer.revision,
    expected_price_pkr: offer.price_pkr,
  });
}

export async function readScreen({ name, row, api, carrier, filters }, signal) {
  const list = (path) => api.list(path, signal, carrier);
  if (name === "vehicles")
    return { items: await api.list("/users/me/vehicles", signal) };
  if (name === "post") return {};
  if (name === "load") {
    const load = await api.request(
      (carrier ? "/marketplace" : "") + "/loads/" + row.id,
      { signal, carrier },
    );
    const offers = carrier
      ? await list("/offers?load_id=" + row.id + "&status=submitted")
      : load.status === "draft"
        ? []
        : await list("/loads/" + row.id + "/offers");
    const photos = carrier ? [] : await list("/loads/" + row.id + "/images");
    return { load, offers, photos };
  }
  if (name === "trip" || name === "booking") {
    const path = "/bookings/" + row.id;
    const booking = await api.request(path, { signal, carrier });
    if (carrier && booking.carrier_id !== carrier)
      throw Error("Booking unavailable.");
    if (name === "booking") {
      const offer = await api.request("/offers/" + booking.offer_id, {
        carrier,
        signal,
      });
      if (
        offer.carrier_id !== booking.carrier_id ||
        offer.load_id !== booking.load_id
      )
        throw Error("Offer unavailable.");
      return { booking, offer };
    }
    return { booking, events: await list(path + "/events") };
  }
  return {
    items: await list(
      name === "loads"
        ? carrier
          ? feedPath(filters)
          : "/users/me/loads"
        : "/" + name,
    ),
  };
}
