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
