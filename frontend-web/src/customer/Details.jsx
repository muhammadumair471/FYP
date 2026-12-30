import RoadMap from "../components/RoadMap";
import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { ShieldCheck, RefreshCw } from "lucide-react";
import { api } from "../services/api";
import { money } from "../utils/format";
import {
  get,
  all,
  post,
  root,
  pk,
  Empty,
  Badge,
  RouteName,
  Seed,
  useData,
  Confirm,
} from "./shared";

function Photo({ path }) {
  const [url, set] = useState("");
  useEffect(() => {
    let object;
    const ctrl = new AbortController();
    api
      .get(path, { responseType: "blob", signal: ctrl.signal })
      .then((r) => {
        if (!ctrl.signal.aborted) {
          object = URL.createObjectURL(r.data);
          set(object);
        }
      })
      .catch(() => {
        if (!ctrl.signal.aborted) set(null);
      });
    return () => {
      ctrl.abort();
      if (object) URL.revokeObjectURL(object);
    };
  }, [path]);
  return url ? (
    <img src={url} alt="Private shipment attachment" />
  ) : url === null ? (
    "Photo unavailable"
  ) : (
    "Loading photo…"
  );
}
function Heading({ title, load, catalog, reload, id, status }) {
  return (
    <>
      <div className="cp-between">
        <h1>{title}</h1>
        <button onClick={reload}>
          <RefreshCw /> Refresh
        </button>
      </div>
      <div className="cp-between">
        <RouteName load={load} catalog={catalog} />
        <Seed id={id} />
        <Badge state={status} />
      </div>
      <RoadMap load={load} />
    </>
  );
}
export function LoadDetail({ catalog }) {
  const { id } = useParams(),
    path = "/loads/" + encodeURIComponent(id),
    nav = useNavigate();
  const [action, set] = useState("");
  const { value, notice, reload } = useData(async (signal) => {
    const load = await get(path, signal);
    const photos = await get(path + "/images", signal);
    const booking =
      load.status === "booked"
        ? (await get("/bookings?load_id=" + id, signal)).items[0]
        : null;
    return { load, photos, booking };
  });
  if (notice) return notice;
  const { load: l, photos, booking } = value;
  return (
    <>
      <Heading
        title="Shipment details"
        load={l}
        catalog={catalog}
        reload={reload}
        id={id}
        status={l.status}
      />
      <section className="cp-box">
        <dl className="cp-grid">
          {Object.entries({
            Pickup: l.pickup_address,
            Destination: l.destination_address,
            "Pickup from": pk(l.pickup_start),
            "Pickup until": pk(l.pickup_end),
            Goods: l.goods_type,
            Category: l.goods_category,
            Weight: l.weight_kg && l.weight_kg + " kg",
            Vehicle: catalog.categories.find((c) => c.id === l.category_id)
              ?.label,
            Dimensions:
              l.dimensions_cm &&
              [
                l.dimensions_cm.length,
                l.dimensions_cm.width,
                l.dimensions_cm.height,
              ].join(" × ") + " cm",
            Budget: l.budget_pkr && money(l.budget_pkr),
            Notes: l.notes,
            "Cancellation reason": l.cancellation_reason,
          }).map(
            ([key, v]) =>
              v && (
                <div key={key}>
                  <dt>{key}</dt>
                  <dd>{v}</dd>
                </div>
              ),
          )}
        </dl>
        <div className="cp-photos">
          {photos.items.map((p) => (
            <Photo key={p.id} path={path + "/images/" + p.id} />
          ))}
        </div>
      </section>
      <div className="cp-actions">
        {l.status === "draft" && (
          <button className="btn" onClick={() => set("publish")}>
            Publish draft
          </button>
        )}
        {l.status === "open" && (
          <Link className="btn" to={root + path + "/offers"}>
            Compare offers
          </Link>
        )}
        {booking && (
          <Link className="btn" to={root + "/bookings/" + booking.id}>
            View booking
          </Link>
        )}
        {["draft", "open"].includes(l.status) && (
          <button className="cp-danger" onClick={() => set("cancel")}>
            Cancel shipment
          </button>
        )}
      </div>
      {action && (
        <Confirm
          title={
            action === "cancel"
              ? "Cancel this shipment?"
              : "Publish saved draft?"
          }
          reason={action === "cancel"}
          danger={action === "cancel"}
          close={() => set("")}
          label={action === "cancel" ? "Confirm cancellation" : "Publish now"}
          submit={async (key, reason) => {
            await post(
              path + "/" + action,
              reason ? { reason } : undefined,
              key,
            );
            if (action === "cancel") nav(root + "/loads");
            else reload();
          }}
        >
          {action === "cancel"
            ? "This closes any submitted offers."
            : "Only successfully uploaded photos will be included."}
        </Confirm>
      )}
    </>
  );
}
export function Offers({ catalog }) {
  const { id } = useParams(),
    nav = useNavigate(),
    path = "/loads/" + encodeURIComponent(id);
  const [selected, select] = useState(null),
    [sort, order] = useState("price_asc"),
    [cursor, page] = useState("");
  const { notice, value, reload } = useData(
    (signal) =>
      Promise.all([
        get(path, signal),
        get(
          path +
            "/offers?status=submitted&sort=" +
            sort +
            "&limit=12" +
            (cursor ? "&cursor=" + encodeURIComponent(cursor) : ""),
          signal,
        ),
      ]),
    sort + cursor,
  );
  if (notice) return notice;
  const [load, offers] = value;
  return (
    <>
      <Link to={root + path}>← Shipment details</Link>
      <Heading
        title="Compare offers"
        load={load}
        id={id}
        status={load.status}
        catalog={catalog}
        reload={reload}
      />
      <div className="cp-between">
        <p>
          Review transporter prices in PKR and approve one offer to book. Times
          are in Pakistan time.
        </p>
        <select
          aria-label="Sort offers"
          value={sort}
          onChange={(e) => {
            order(e.target.value);
            page("");
          }}
        >
          <option value="price_asc">Lowest price</option>
          <option value="price_desc">Highest price</option>
          <option value="newest">Newest</option>
        </select>
      </div>
      {!offers.items.length && (
        <Empty>No active offers yet. Refresh to check again.</Empty>
      )}
      {offers.items.map((o) => (
        <article key={o.id} className="cp-box">
          <div className="cp-between">
            <h2>{o.carrier_name}</h2>
            <h2>{money(o.price_pkr)}</h2>
          </div>
          <div className="cp-actions">
            {o.verification_status === "verified" && <ShieldCheck />}
            {o.verification_status
              ? "Company verification · " + o.verification_status
              : "Verification unavailable"}
          </div>
          <dl className="cp-grid">
            <div>
              <dt>Estimated pickup</dt>
              <dd>{pk(o.estimated_pickup)}</dd>
            </div>
            <div>
              <dt>Estimated delivery</dt>
              <dd>{pk(o.estimated_delivery)}</dd>
            </div>
          </dl>
          <div className="cp-between">
            <p className="whitespace-pre-wrap">
              <b>Transporter requirements</b>
              <br />
              {o.message || "None specified."}
            </p>
            {load.status === "open" &&
            o.estimated_pickup &&
            new Date(o.estimated_pickup) > new Date() ? (
              <button className="btn" onClick={() => select(o)}>
                Approve offer
              </button>
            ) : (
              <span>Unavailable</span>
            )}
          </div>
        </article>
      ))}
      <div className="cp-actions">
        {cursor && <button onClick={() => page("")}>First page</button>}
        {offers.next_cursor && (
          <button onClick={() => page(offers.next_cursor)}>Next page</button>
        )}
      </div>
      {selected && (
        <Confirm
          title="Confirm booking?"
          label="Confirm approval"
          close={() => select(null)}
          submit={async (key) => {
            const b = await post(
              "/offers/" + selected.id + "/accept",
              {
                load_id: id,
                expected_revision: selected.revision,
                expected_price_pkr: selected.price_pkr,
              },
              key,
            );
            nav(root + "/bookings/" + b.id, { replace: true });
          }}
        >
          <b>
            {selected.carrier_name} · {money(selected.price_pkr)}
          </b>
          <p>Pickup {pk(selected.estimated_pickup)}</p>
          <p>Delivery {pk(selected.estimated_delivery)}</p>
          {selected.message && (
            <p className="whitespace-pre-wrap">
              <b>Transporter requirements</b>
              <br />
              {selected.message}
            </p>
          )}
          <p>
            This closes competing offers. Arrange payment directly with the
            transporter.
          </p>
        </Confirm>
      )}
    </>
  );
}
export function Booking({ catalog }) {
  const { id } = useParams(),
    path = "/bookings/" + encodeURIComponent(id);
  const [action, set] = useState("");
  const {
    value: b,
    notice,
    reload,
  } = useData(async (signal) => {
    const booking = await get(path, signal);
    const [quote, events] = await Promise.all([
      get("/offers/" + booking.offer_id, signal),
      all(path + "/events?track=cancellation", signal),
    ]);
    return { ...booking, quote, last: events.at(-1) };
  });
  if (notice) return notice;
  const actions =
    b.cancellation !== "requested"
      ? ["requested"]
      : b.last?.party === "carrier"
        ? ["approved", "rejected"]
        : [];
  const labels = {
    requested: "Request cancellation",
    approved: "Approve cancellation",
    rejected: "Decline cancellation",
  };
  return (
    <>
      <Heading
        title="Booking details"
        load={b.terms}
        catalog={catalog}
        id={b.load_id}
        status={b.status}
        reload={reload}
      />
      <section className="cp-box">
        <div className="cp-between">
          <h2>{b.quote.carrier_name}</h2>
          <h2>{money(b.agreed_pkr)}</h2>
        </div>
        <dl className="cp-grid">
          <div>
            <dt>Estimated pickup</dt>
            <dd>{pk(b.terms.estimated_pickup)}</dd>
          </div>
          <div>
            <dt>Estimated delivery</dt>
            <dd>{pk(b.terms.estimated_delivery)}</dd>
          </div>
        </dl>
        {b.quote.message && (
          <p className="whitespace-pre-wrap">
            <b>Transporter requirements</b>
            <br />
            {b.quote.message}
          </p>
        )}
        <p>
          Direct offline payment · {b.arrangement}. No payment is collected
          here.
        </p>
        {b.last && (
          <p>
            Cancellation {b.last.event} by {b.last.party} · {b.last.summary}
          </p>
        )}
      </section>
      <div className="cp-actions">
        <Link className="btn" to={root + path + "/status"}>
          Trip status
        </Link>
        <Link to={root + "/loads/" + b.load_id}>Shipment details</Link>
        {["confirmed", "scheduled"].includes(b.status) &&
          actions.map((a) => (
            <button className="cp-danger" key={a} onClick={() => set(a)}>
              {labels[a]}
            </button>
          ))}
      </div>
      {action && (
        <Confirm
          title={labels[action] + "?"}
          label={labels[action]}
          danger
          reason
          close={() => set("")}
          submit={async (key, reason) => {
            await post(path + "/cancellation", { event: action, reason }, key);
            reload();
          }}
        >
          Cancellation requires both parties’ agreement before pickup. Your
          reason is shared with the transporter.
        </Confirm>
      )}
    </>
  );
}
export function Trip({ catalog }) {
  const { id } = useParams(),
    path = "/bookings/" + encodeURIComponent(id);
  const { notice, value, reload } = useData((signal) =>
    Promise.all([get(path, signal), all(path + "/events", signal)]),
  );
  if (notice) return notice;
  const [b, events] = value;
  return (
    <>
      <Link to={root + path}>← Booking details</Link>
      <Heading
        title="Trip status"
        load={b.terms}
        catalog={catalog}
        status={b.status}
        id={b.load_id}
        reload={reload}
      />
      <p>Last reported milestones · Refresh for updates</p>
      <section className="cp-box">
        {!events.length ? (
          <Empty>No updates yet.</Empty>
        ) : (
          <ol className="cp-timeline">
            {events.map((e) => (
              <li key={e.id}>
                <b>
                  {e.track} · {e.event.replaceAll("_", " ")}
                </b>
                <p>
                  {pk(e.created_at)} · {e.party}
                </p>
                {e.summary && <p>{e.summary}</p>}
              </li>
            ))}
          </ol>
        )}
      </section>
    </>
  );
}
