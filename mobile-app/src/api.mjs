export function endpoint(raw, dev) {
  const url = (raw || "").trim().replace(/\/+$/, "");
  if (
    !/^https?:\/\/[a-zA-Z0-9.-]+(:\d{1,5})?\/api\/v1$/.test(url) ||
    (!dev && !url.startsWith("https://"))
  )
    throw Error(
      "Set EXPO_PUBLIC_API_URL to the API address ending in /api/v1. Release builds require HTTPS.",
    );
  return url;
}

export function client(base, token, expire) {
  async function request(path, { body, key, carrier, signal } = {}) {
    if (!path.startsWith("/") || path.includes("..") || path.includes("\\"))
      throw Error("Invalid request path.");
    const headers = { Accept: "application/json" };
    if (token) headers.Authorization = "Bearer " + token;
    if (carrier) headers["X-Carrier-Id"] = carrier;
    if (key) headers["Idempotency-Key"] = key;
    const multipart = body instanceof FormData;
    if (!multipart && body !== undefined)
      headers["Content-Type"] = "application/json";
    const ctrl = new AbortController();
    const cancel = () => ctrl.abort();
    if (signal?.aborted) cancel();
    signal?.addEventListener("abort", cancel);
    const timer = setTimeout(cancel, 20000);
    try {
      const res = await fetch(base + path, {
        headers,
        method: key || body !== undefined ? "POST" : "GET",
        body: multipart ? body : JSON.stringify(body),
        credentials: "omit",
        signal: ctrl.signal,
      });
      if (!res.ok) {
        if (res.status === 401 && token) expire?.();
        throw Error(
          {
            401: token
              ? "Session expired. Sign in again."
              : "Check your email and password.",
            403: "You do not have permission for this action.",
            404: "This record is no longer available.",
            409:
              path === "/auth/register"
                ? "This account already exists."
                : "The record changed or already exists. Refresh and review before retrying.",
            413: multipart
              ? "Photo exceeds the 5 MB limit."
              : "Request is too large. Reduce the submitted data.",
            415: "Choose a valid JPEG or PNG photo.",
            422: "Check your entries, dates and required fields.",
            429: "Too many attempts. Try again later.",
          }[res.status] || "Server error. Please retry.",
        );
      }
      return res.status === 204 ? null : await res.json();
    } catch (e) {
      if (ctrl.signal.aborted || e instanceof TypeError)
        throw Error(
          "Cannot reach Dispatch AI. Check your connection and backend URL.",
        );
      throw e;
    } finally {
      clearTimeout(timer);
      signal?.removeEventListener("abort", cancel);
    }
  }
  async function list(path, signal, carrier) {
    const rows = [];
    let cursor;
    do {
      const page = await request(
        path +
          (path.includes("?") ? "&" : "?") +
          "limit=100" +
          (cursor ? "&cursor=" + encodeURIComponent(cursor) : ""),
        { signal, carrier },
      );
      if (
        carrier &&
        page.items.some((r) => r.carrier_id && r.carrier_id !== carrier)
      )
        throw Error("Carrier mismatch.");
      rows.push(...page.items);
      cursor = page.next_cursor;
    } while (cursor);
    return rows;
  }
  return { request, list };
}

export function scopes(user, grants, companies) {
  const items = [];
  if (grants.global_roles.includes("customer"))
    items.push({ name: "Customer", carrier: null });
  if (grants.global_roles.includes("transporter")) {
    if (user.personal_carrier_id)
      items.push({
        name: "Personal carrier",
        carrier: user.personal_carrier_id,
      });
    for (const m of grants.memberships) {
      if (m.can_bid && m.carrier_id)
        items.push({
          name:
            (companies.find((c) => c.id === m.company_id)?.name || "Company") +
            " · " +
            m.company_id.slice(0, 8),
          carrier: m.carrier_id,
        });
    }
  }
  return items;
}

export function pkt(text) {
  const local = text?.trim().replace(" ", "T");
  const iso = local + ":00+05:00";
  if (
    !/^\d{4}-\d\d-\d\dT\d\d:\d\d$/.test(local) ||
    !Number.isFinite(Date.parse(iso)) ||
    new Date(Date.parse(iso) + 18000000).toISOString().slice(0, 16) !== local
  )
    throw Error(
      "Use a valid Pakistan date and time in YYYY-MM-DD HH:mm format.",
    );
  return iso;
}
export function shipment(f) {
  const start = pkt(f.start),
    end = pkt(f.end);
  const delta = Date.parse(end) - Date.parse(start);
  if (
    Date.parse(start) <= Date.now() ||
    Date.parse(start) > Date.now() + 365 * 86400000 ||
    delta <= 0 ||
    delta > 7 * 86400000
  )
    throw Error(
      "Choose a future pickup within 365 days and a window up to seven days.",
    );
  if (
    !f.pickup_id ||
    !f.destination_id ||
    !f.category_id ||
    !f.goods_category ||
    !f.pickup_address?.trim() ||
    !f.destination_address?.trim() ||
    !f.goods_type?.trim()
  )
    throw Error("Complete both stops, vehicle and goods details.");
  if (
    f.pickup_id === f.destination_id &&
    f.pickup_address.trim().toLowerCase() ===
      f.destination_address.trim().toLowerCase()
  )
    throw Error("Choose distinct pickup and delivery stops.");
  if (!/^\d{1,9}(\.\d{1,3})?$/.test(f.weight) || +f.weight <= 0)
    throw Error("Enter positive kilograms with up to three decimal places.");
  return {
    pickup_id: f.pickup_id,
    destination_id: f.destination_id,
    pickup_address: f.pickup_address.trim(),
    destination_address: f.destination_address.trim(),
    goods_category: f.goods_category,
    goods_type: f.goods_type.trim(),
    category_id: f.category_id,
    weight_kg: f.weight,
    pickup_start: start,
    pickup_end: end,
    notes: f.notes?.trim() || null,
  };
}
export function quote(f, load) {
  const pickup = pkt(f.start),
    delivery = pkt(f.end),
    time = Date.parse(pickup);
  if (!/^\d{1,14}(\.\d{1,2})?$/.test(f.price) || +f.price <= 0)
    throw Error("Enter a positive PKR amount with up to two decimal places.");
  if (!(
    time > Date.now() &&
    time >= Date.parse(load.pickup_start) &&
    time < Date.parse(load.pickup_end) &&
    Date.parse(delivery) > time
  ))
    throw Error(
      "Pickup must be in the future within the window. Delivery must follow pickup.",
    );
  return {
    price_pkr: f.price,
    currency: "PKR",
    estimated_pickup: pickup,
    estimated_delivery: delivery,
    message: f.notes?.trim() || null,
  };
}
export function writer(request, uuid) {
  const keys = new Map();
  return (path, body, carrier) => {
    const signature = JSON.stringify([path, body, carrier]);
    if (!keys.has(signature)) keys.set(signature, uuid());
    return request(path, { body, carrier, key: keys.get(signature) });
  };
}
