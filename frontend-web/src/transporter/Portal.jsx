import { useState } from "react";
import {
  Link,
  NavLink,
  Routes,
  Route,
  Navigate,
  useParams,
  useLocation,
} from "react-router-dom";
import { LayoutDashboard, Truck, Send, Package, RefreshCw } from "lucide-react";
import { useSession } from "../hooks/useSession";
import { workspaces } from "../routes/workspaces";
import { api } from "../services/api";
import { all, useData, Badge, Empty, pk, Seed } from "../customer/shared";
import { money } from "../utils/format";
import Assets from "../fleet/Assets";
import { Scope } from "../fleet/shared";
import { Filters, LoadDetail, Shipment, SchedulePickup } from "./Loads";
import "../customer/portal.css";

import { Context, useCarrier } from "./carrier";
const links = [
  [LayoutDashboard, "Overview", "overview"],
  [Package, "Available loads", "loads"],
  [Send, "My offers", "offers"],
  [Truck, "Bookings", "bookings"],
];

export default function Transporter() {
  const session = useSession(),
    { scope } = useParams();
  const group = workspaces(session).find(
    (g) =>
      g.role === "transporter" &&
      (g.company || "personal") === scope &&
      g.carrier,
  );
  return group ? (
    <Portal key={session.user.id + group.root + group.carrier} group={group} />
  ) : (
    <main className="wrap py-10">
      <p role="alert">Transporter access unavailable for this account.</p>
      <Link to="/dashboard">Return to workspace</Link>
    </main>
  );
}
function Portal({ group }) {
  const { company, carrier, root } = group,
    { pathname } = useLocation();
  const { value, notice } = useData(async (signal) => {
    const [cities, categories, companies] = await Promise.all([
      all("/locations", signal),
      all("/vehicle-categories", signal),
      company ? all("/companies", signal) : [],
    ]);
    return {
      cities,
      categories,
      name: company
        ? companies.find((c) => c.id === company)?.name || "Company " + company
        : "Personal",
    };
  });
  const headers = { "X-Carrier-Id": carrier };
  async function read(path, signal, params) {
    const { data } = await api.get(path, { headers, signal, params });
    for (const row of data.items || [data]) {
      if (row.carrier_id && row.carrier_id !== carrier)
        throw new Error("Carrier mismatch");
    }
    return data;
  }
  const schedule = (id, data, key) =>
    api.post("/bookings/" + id + "/personal-service", data, {
      headers: { ...headers, "Idempotency-Key": key },
    });
  const quote = (id, data, key, previous) => {
    const url = previous
      ? "/offers/" + previous.id + "/revisions"
      : "/loads/" + id + "/offers";
    return api.post(
      url,
      previous ? { ...data, expected_revision: previous.revision } : data,
      {
        headers: { ...headers, "Idempotency-Key": key },
      },
    );
  };
  return (
    <main className="customer wrap">
      <div className="cp-between">
        <b>Transporter · {value?.name || "Loading..."}</b>
        <Link to="/dashboard">Switch workspace</Link>
      </div>
      <div
        role="navigation"
        aria-label="Transporter portal"
        className="cp-menu"
      >
        {!company && (
          <NavLink to={root + "/vehicles"}>
            <Truck /> My vehicles
          </NavLink>
        )}
        {links.map(([Icon, label, path]) => (
          <NavLink key={path} to={root + "/" + path}>
            <Icon />
            {label}
          </NavLink>
        ))}
      </div>
      {notice || (
        <Context.Provider value={{ ...value, root, read, quote, schedule }}>
          <Routes key={pathname}>
            <Route
              path="overview"
              element={
                <>
                  <h1>Transporter dashboard</h1>
                  <p>Browse open shipments and track your quotes and trips.</p>
                  {!company && (
                    <section className="cp-box cp-between">
                      <div>
                        <h2>Your trucks</h2>
                        <p>
                          Save each truck’s body type, cargo length and maximum
                          payload. You can quote before adding a truck.
                        </p>
                      </div>
                      <Link className="btn" to={root + "/vehicles"}>
                        Manage trucks
                      </Link>
                    </section>
                  )}
                  <Board kind="loads" compact />
                  <Board kind="offers" compact />
                  <Board kind="bookings" compact />
                </>
              }
            />
            {!company && (
              <Route path="vehicles" element={<PersonalVehicles />} />
            )}
            <Route path="loads" element={<Board kind="loads" />} />
            <Route path="loads/:id" element={<LoadDetail />} />
            <Route path="loads/:id/offer" element={<LoadDetail bidding />} />
            <Route path="offers" element={<Board kind="offers" />} />
            <Route path="bookings" element={<Board kind="bookings" />} />
            <Route path="bookings/:id/status" element={<Trip />} />
            <Route
              path="*"
              element={<Navigate replace to={root + "/overview"} />}
            />
          </Routes>
        </Context.Provider>
      )}
    </main>
  );
}
function PersonalVehicles() {
  const { categories, cities, root } = useCarrier();
  const { value, notice, reload } = useData((signal) =>
    all("/users/me/vehicles", signal),
  );
  return (
    <>
      <h1>My vehicles</h1>
      <p>
        Add each truck separately. Enter the usable cargo length in feet and the
        maximum registered payload in kilograms. Mark trucks in use as
        unavailable. The availability end date is excluded.
      </p>
      <Link to={root + "/loads"}>See available loads →</Link>
      {notice || (
        <Scope.Provider
          value={{
            base: "/users/me",
            vehicles: value,
            categories,
            cities,
            reload,
            personal: true,
          }}
        >
          <Assets page="vehicles" />
        </Scope.Provider>
      )}
    </>
  );
}

const active = ["in_transit", "scheduled", "confirmed"];
const titles = {
  loads: "Available loads",
  offers: "My offers",
  bookings: "Active bookings",
};
function Board({ kind, compact }) {
  const { root } = useCarrier();
  const [filters, set] = useState({});
  const booking = kind === "bookings";
  const options = booking
    ? [...active, "delivered", "cancelled"]
    : [
        "submitted",
        "accepted",
        "declined",
        "withdrawn",
        "superseded",
        "cancelled",
        "expired",
      ];
  const title = booking && filters.status ? "Bookings" : titles[kind];
  return (
    <section>
      <div className="cp-between">
        {compact ? (
          <>
            <h2>{title}</h2>
            <Link to={root + "/" + kind}>View all →</Link>
          </>
        ) : (
          <h1>{title}</h1>
        )}
        {!compact && kind !== "loads" && (
          <select
            aria-label="Filter by status"
            onChange={(e) =>
              set(e.target.value ? { status: e.target.value } : {})
            }
          >
            <option value="">{booking ? "Active only" : "All statuses"}</option>
            {options.map((s) => (
              <option key={s} value={s}>
                {s.replaceAll("_", " ")}
              </option>
            ))}
          </select>
        )}
      </div>
      {!compact && kind === "loads" && <Filters apply={set} />}
      {booking && !filters.status ? (
        active.map((status) => (
          <Records
            key={status}
            kind={kind}
            compact={compact}
            filters={{ status }}
            grouped
          />
        ))
      ) : (
        <Records
          key={JSON.stringify(filters)}
          kind={kind}
          filters={filters}
          compact={compact}
        />
      )}
    </section>
  );
}
function Records({ kind, filters, compact, grouped }) {
  const { read, root } = useCarrier();
  const [cursor, set] = useState();
  const { value, notice, reload } = useData(
    (signal) =>
      read("/" + kind, signal, { ...filters, limit: compact ? 3 : 12, cursor }),
    cursor,
  );
  const heading = grouped ? filters.status.replaceAll("_", " ") : "";
  return (
    <div className="cp-box">
      {kind === "loads" && (
        <button
          className="green"
          onClick={() => (cursor ? set(undefined) : reload())}
        >
          Refresh loads
        </button>
      )}
      {grouped && <h2 className="capitalize">{heading}</h2>}
      {notice || (
        <>
          {!value.items.length &&
            (grouped ? (
              <p>No {heading} bookings.</p>
            ) : (
              <Empty>
                {kind === "loads"
                  ? "No open loads found. Clear filters or refresh to check for new shipments."
                  : "No offers found."}
              </Empty>
            ))}
          {value.items.map((item) =>
            kind === "offers" ? (
              <div key={item.id} className="cp-row">
                <div>
                  <b>
                    {money(item.price_pkr)} · Load #{item.load_id.slice(0, 8)}
                  </b>{" "}
                  <Seed id={item.load_id} />
                  <p>
                    Pickup {pk(item.estimated_pickup)} · Delivery{" "}
                    {pk(item.estimated_delivery)}
                  </p>
                  {item.message && (
                    <p className="whitespace-pre-wrap">
                      Requirements · {item.message}
                    </p>
                  )}
                </div>
                <div className="cp-actions">
                  <Badge state={item.status} />
                  {item.status === "submitted" && (
                    <>
                      <span>Awaiting customer approval</span>
                      <Link to={root + "/loads/" + item.load_id}>
                        View load
                      </Link>
                      <Link to={root + "/loads/" + item.load_id + "/offer"}>
                        Revise offer
                      </Link>
                    </>
                  )}
                  {item.status === "accepted" && (
                    <Link to={root + "/bookings"}>Bookings</Link>
                  )}
                </div>
              </div>
            ) : kind === "loads" ? (
              <article className="cp-row" key={item.id}>
                <Link to={root + "/loads/" + item.id}>
                  <Shipment load={item} id={item.id} />
                </Link>
                <div className="cp-actions">
                  <Badge state={item.status} />
                  <Link to={root + "/loads/" + item.id}>Details →</Link>
                  <Link
                    className="btn"
                    to={root + "/loads/" + item.id + "/offer"}
                  >
                    Quote a price
                  </Link>
                </div>
              </article>
            ) : (
              <Link
                key={item.id}
                className="cp-row"
                to={root + "/bookings/" + item.id + "/status"}
              >
                <Shipment load={item.terms} id={item.load_id} />
                <div className="cp-actions">
                  <b>{money(item.agreed_pkr)}</b>
                  <Badge state={item.status} />
                  <b>
                    {item.status === "confirmed" && root.endsWith("/personal")
                      ? "Select vehicle · "
                      : ""}
                    Trip status →
                  </b>
                </div>
              </Link>
            ),
          )}
          {!compact && (
            <div className="cp-actions">
              {cursor && (
                <button onClick={() => set(undefined)}>First page</button>
              )}
              {value.next_cursor && (
                <button onClick={() => set(value.next_cursor)}>
                  Next page
                </button>
              )}
            </div>
          )}
        </>
      )}
    </div>
  );
}
function Trip() {
  const { id } = useParams(),
    { read, root } = useCarrier();
  const path = "/bookings/" + encodeURIComponent(id);
  const { value, notice, reload } = useData(async (signal) => {
    const booking = await read(path, signal);
    const events = [];
    let cursor;
    do {
      const result = await read(path + "/events", signal, {
        cursor,
        limit: 100,
      });
      events.push(...result.items);
      cursor = result.next_cursor;
    } while (cursor);
    return { ...booking, events: events.sort((a, b) => b.seq - a.seq) };
  });
  return (
    <>
      <Link to={root + "/bookings"}>← Bookings</Link>
      <div className="cp-between">
        <h1>Trip status</h1>
        <button onClick={reload}>
          <RefreshCw /> Refresh
        </button>
      </div>
      {notice || (
        <>
          <div className="cp-box">
            <div className="cp-between">
              <Shipment load={value.terms} id={value.load_id} detail />
              <Badge state={value.status} />
            </div>
            <p>Booking ID {value.id}</p>
            <b>{money(value.agreed_pkr)} · Direct payment offline</b>
            <p>
              Arrangement {value.arrangement} · Cancellation{" "}
              {value.cancellation}
            </p>
            <p>Estimated delivery {pk(value.terms.estimated_delivery)}</p>
          </div>
          {value.status === "confirmed" &&
            value.cancellation !== "requested" &&
            (root.endsWith("/personal") ? (
              value.terms.estimated_pickup &&
              value.terms.estimated_delivery && (
                <SchedulePickup key={id} booking={value} onScheduled={reload} />
              )
            ) : (
              <p>
                Have your fleet owner or dispatcher assign a vehicle and driver
                on the dispatch board.
              </p>
            ))}
          <h2>Booking history</h2>
          {value.events.length ? (
            <ol className="cp-box cp-timeline">
              {value.events.map((e) => (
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
          ) : (
            <Empty>No updates yet.</Empty>
          )}
        </>
      )}
    </>
  );
}
