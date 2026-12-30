import { money } from "../utils/format";
import RoadMap from "../components/RoadMap";
import { useState, useRef, useEffect } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { pk, Seed, RouteName, useData, problem } from "../customer/shared";
import { useCarrier } from "./carrier";

export function Filters({ apply }) {
  const { cities, categories } = useCarrier();
  const [error, set] = useState("");
  function submit(e) {
    e.preventDefault();
    const filters = Object.fromEntries(
      [...new FormData(e.currentTarget)].filter(([, v]) => v),
    );
    if (+filters.min_weight_kg > +filters.max_weight_kg)
      return set("Minimum weight cannot exceed maximum weight.");
    set("");
    apply(filters);
  }
  return (
    <form
      className="cp-form cp-box"
      onSubmit={submit}
      onReset={() => {
        apply({});
        set("");
      }}
    >
      <div className="cp-grid">
        {["pickup", "destination"].map((field) => (
          <label key={field}>
            {field === "pickup" ? "Pickup city" : "Destination city"}
            <select name={field + "_id"}>
              <option value="">Any city</option>
              {cities.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.city}
                </option>
              ))}
            </select>
          </label>
        ))}
        <label>
          Pickup date (PKT)
          <input type="date" name="pickup_date" />
        </label>
        <label>
          Vehicle category
          <select name="category_id">
            <option value="">Any category</option>
            {categories
              .filter((c) => c.status === "active")
              .map((c) => (
                <option key={c.id} value={c.id}>
                  {c.label}
                </option>
              ))}
          </select>
        </label>
        {["min", "max"].map((k) => (
          <label key={k}>
            {k === "min" ? "Minimum" : "Maximum"} weight (kg)
            <input
              name={k + "_weight_kg"}
              type="number"
              min="0.001"
              max="999999999.999"
              step="0.001"
            />
          </label>
        ))}
      </div>
      {error && <p role="alert">{error}</p>}
      <div className="cp-between">
        <select name="sort" aria-label="Load order">
          <option value="newest">Newest first</option>
          <option value="pickup_asc">Earliest pickup</option>
          <option value="weight_asc">Lightest first</option>
          <option value="weight_desc">Heaviest first</option>
        </select>
        <div className="cp-actions">
          <button type="reset">Clear</button>
          <button className="btn">Apply filters</button>
        </div>
      </div>
    </form>
  );
}
export function Shipment({ load, id, detail = false }) {
  const catalog = useCarrier();
  const dims = load.dimensions_cm;
  return (
    <div>
      <RouteName load={load} catalog={catalog} />
      <Seed id={id} />
      <p>
        {load.goods_category} · {load.weight_kg} kg ·{" "}
        {catalog.categories.find((c) => c.id === load.category_id)?.label ||
          "Category unavailable"}
      </p>
      <p>
        Pickup {pk(load.pickup_start)}
        {detail && " – " + pk(load.pickup_end)}
      </p>
      {detail && dims && (
        <p>
          {dims.length} × {dims.width} × {dims.height} cm
        </p>
      )}
      {detail && <RoadMap load={load} publicOnly />}
      <p>Load #{id.slice(0, 8)}</p>
    </div>
  );
}
export function LoadDetail({ bidding }) {
  const { root, read } = useCarrier(),
    { id } = useParams();
  const path = "/loads/" + encodeURIComponent(id);
  const { notice, value } = useData(async (signal) => {
    const load = await read("/marketplace" + path, signal);
    const offers = await read("/offers", signal, {
      load_id: id,
      status: "submitted",
      limit: 1,
    });
    return { load, previous: offers.items[0] };
  });
  return (
    <>
      <Link to={root + "/loads"}>← Available loads</Link>
      <h1>{bidding ? "Submit offer" : "Load details"}</h1>
      {notice || (
        <>
          <div className="cp-box">
            <Shipment load={value.load} id={id} detail />
          </div>
          {Date.parse(value.load.pickup_end) <= Date.now() ? (
            <p role="alert">The pickup window has closed.</p>
          ) : bidding ? (
            <Quote load={value.load} previous={value.previous} />
          ) : value.previous ? (
            <div className="cp-box">
              <p>
                This carrier already has an active offer.{" "}
                {money(value.previous.price_pkr)} is awaiting customer approval.
              </p>
              <Link to={root + path + "/offer"}>Revise offer</Link>
            </div>
          ) : (
            <Link className="btn" to={root + path + "/offer"}>
              Make an offer
            </Link>
          )}
        </>
      )}
      <p className="mt-4">
        You can browse without a vehicle. To submit an offer, you need an
        available vehicle of the required category with enough registered
        capacity for the pickup date.
        {root === "/dashboard/transporter/personal" && (
          <Link className="green" to={root + "/vehicles"}>
            {" "}
            Add or update a vehicle
          </Link>
        )}
      </p>
    </>
  );
}
// datetime-local has no offset. Display the existing estimate in Pakistan time.
function localTime(value) {
  if (!value) return "";
  return new Date(Date.parse(value) + 5 * 3600000).toISOString().slice(0, 16);
}

function Quote({ load, previous }) {
  const { quote, name, root } = useCarrier(),
    go = useNavigate();
  const [busy, setBusy] = useState(false),
    [error, set] = useState("");
  const attempt = useRef({}),
    mounted = useRef(false);
  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
    };
  }, []);
  async function submit(e) {
    e.preventDefault();
    if (busy) return;
    const fields = Object.fromEntries(new FormData(e.currentTarget));
    const body = {
      price_pkr: fields.amount.trim(),
      currency: "PKR",
      estimated_pickup: fields.pickup + ":00+05:00",
      estimated_delivery: fields.delivery + ":00+05:00",
      message: fields.message.trim() || null,
    };
    if (
      !/^[0-9]{1,14}(?:[.][0-9]{1,2})?$/.test(body.price_pkr) ||
      Number(body.price_pkr) <= 0
    )
      return set("Enter a positive PKR amount with up to two decimal places.");
    const start = Date.parse(body.estimated_pickup),
      end = Date.parse(body.estimated_delivery);
    if (!(
      start > Date.now() &&
      start >= Date.parse(load.pickup_start) &&
      start < Date.parse(load.pickup_end)
    ))
      return set("Choose a future pickup within the window, before it ends.");
    if (!(end > start)) return set("Delivery must be after pickup.");
    const json = JSON.stringify(body);
    if (attempt.current.json !== json)
      attempt.current = { json, key: crypto.randomUUID() };
    setBusy(true);
    set("");
    try {
      await quote(load.id, body, attempt.current.key, previous);
      if (mounted.current) go(root + "/offers", { replace: true });
    } catch (err) {
      setBusy(false);
      set(
        {
          403: "Offer blocked. Check your bidding permission and make sure an available vehicle matches the category, weight and pickup date.",
          409: "This load may have closed or already have an offer. Check My offers.",
          422: "Check amount, timing and notes.",
        }[err.response?.status] || problem(err),
      );
    }
  }
  return (
    <form className="cp-box cp-form" onSubmit={submit}>
      <h2>
        {previous ? "Revise offer" : "Set your price"} · {name}
      </h2>
      {previous && (
        <p>
          Your current offer is {money(previous.price_pkr)}. Sending a revision
          replaces it.
        </p>
      )}
      <p>
        Enter your total price for this load. The customer must approve your
        offer before a booking is created. Payment is arranged directly.
      </p>
      <fieldset disabled={busy}>
        <label>
          Offer amount (PKR)
          <input
            name="amount"
            defaultValue={previous?.price_pkr}
            inputMode="decimal"
            required
            maxLength={17}
          />
        </label>
        <div className="cp-grid">
          <label>
            Estimated pickup (PKT)
            <input
              type="datetime-local"
              required
              name="pickup"
              defaultValue={localTime(previous?.estimated_pickup)}
            />
          </label>
          <label>
            Estimated delivery (PKT)
            <input
              type="datetime-local"
              required
              name="delivery"
              defaultValue={localTime(previous?.estimated_delivery)}
            />
          </label>
        </div>
        <label>
          Notes (optional)
          <textarea
            name="message"
            defaultValue={previous?.message || ""}
            maxLength={1000}
            placeholder="Leave out private contact information."
          />
        </label>
        {error && (
          <p role="alert">
            {error} <Link to={root + "/offers"}>My offers</Link>
          </p>
        )}
        <button className="btn mt-4">
          {busy
            ? "Submitting…"
            : previous
              ? "Send revised offer"
              : "Submit offer"}
        </button>
      </fieldset>
    </form>
  );
}
