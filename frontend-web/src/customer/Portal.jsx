import {
  Link,
  NavLink,
  Navigate,
  Route,
  Routes,
  useLocation,
} from "react-router-dom";
import { useState } from "react";
import {
  Plus,
  Package,
  Truck,
  ClipboardList,
  ChevronRight,
} from "lucide-react";
import { useSession } from "../hooks/useSession";
import { money } from "../utils/format";
import {
  root,
  useData,
  all,
  get,
  Empty,
  RouteName,
  Badge,
  Seed,
  pk,
} from "./shared";
import CreateShipment from "./CreateShipment";
import { LoadDetail, Offers, Booking, Trip } from "./Details";
import "./portal.css";

function List({ catalog, booking = false, recent = false }) {
  const [status, filter] = useState(""),
    [cursor, set] = useState("");
  const section = booking ? "bookings" : "loads";
  const options = booking
    ? ["confirmed", "scheduled", "in_transit", "delivered", "cancelled"]
    : ["open", "draft", "booked", "cancelled", "expired"];
  const path =
    (booking ? "/bookings" : "/users/me/loads") +
    "?limit=" +
    (recent ? 3 : 12) +
    (status ? "&status=" + status : "") +
    (cursor ? "&cursor=" + encodeURIComponent(cursor) : "");
  const { notice, value } = useData((signal) => get(path, signal), path);
  return (
    <section>
      <div className="cp-between">
        {recent ? (
          <>
            <h2>Recent {section}</h2>
            <Link to={root + "/" + section}>All {section} →</Link>
          </>
        ) : (
          <>
            <h1>{booking ? "Bookings" : "My loads"}</h1>
            <select
              aria-label="Filter by status"
              value={status}
              onChange={(e) => {
                filter(e.target.value);
                set("");
              }}
            >
              <option value="">All statuses</option>
              {options.map((s) => (
                <option key={s} value={s}>
                  {s.replaceAll("_", " ")}
                </option>
              ))}
            </select>
          </>
        )}
      </div>
      {notice || (
        <div className="cp-box">
          {!value.items.length && (
            <Empty>
              {booking
                ? "No bookings found. Accept an offer to create one."
                : "No shipments found."}
            </Empty>
          )}
          {value.items.map((item) => {
            const load = booking ? item.terms : item;
            return (
              <article key={item.id} className="cp-row">
                <Link to={root + "/" + section + "/" + item.id}>
                  <RouteName load={load} catalog={catalog} />
                  <Seed id={item.load_id || item.id} />
                  <p>
                    {pk(load.pickup_start)} ·{" "}
                    {load.weight_kg
                      ? Number(load.weight_kg).toLocaleString("en-US") + " kg"
                      : "Weight pending"}
                  </p>
                </Link>
                <div className="cp-actions">
                  {booking && <b>{money(item.agreed_pkr)}</b>}
                  <Badge state={item.status} />
                  <Link to={root + "/" + section + "/" + item.id}>
                    Details <ChevronRight />
                  </Link>
                  {!booking && item.status === "open" && (
                    <Link
                      className="btn"
                      to={root + "/loads/" + item.id + "/offers"}
                    >
                      Review offers
                    </Link>
                  )}
                </div>
              </article>
            );
          })}
          {!recent && (
            <div className="cp-actions">
              {cursor && <button onClick={() => set("")}>First page</button>}
              {value.next_cursor && (
                <button onClick={() => set(value.next_cursor)}>
                  Next page
                </button>
              )}
            </div>
          )}
        </div>
      )}
    </section>
  );
}
function CustomerRoutes() {
  const { pathname } = useLocation();
  const { value, notice } = useData(async (signal) => {
    const [cities, categories] = await Promise.all([
      all("/locations", signal),
      all("/vehicle-categories", signal),
    ]);
    return {
      cities,
      categories: categories.filter((c) => c.status === "active"),
    };
  });
  return (
    <main className="customer wrap">
      <div role="navigation" aria-label="Customer portal" className="cp-menu">
        {[
          [ClipboardList, "Overview", "overview"],
          [Plus, "Create shipment", "new"],
          [Package, "My loads", "loads"],
          [Truck, "Bookings", "bookings"],
        ].map(([Icon, name, path]) => (
          <NavLink key={path} to={root + "/" + path}>
            <Icon />
            {name}
          </NavLink>
        ))}
      </div>
      {notice || (
        <Routes key={pathname}>
          <Route
            path="overview"
            element={
              <>
                <div className="cp-between">
                  <h1>Customer dashboard</h1>
                  <Link className="btn" to={root + "/new"}>
                    <Plus />
                    Create shipment
                  </Link>
                </div>
                <List catalog={value} recent />
                <List catalog={value} recent booking />
              </>
            }
          />
          <Route path="new" element={<CreateShipment catalog={value} />} />
          <Route path="loads" element={<List catalog={value} />} />
          <Route path="loads/:id" element={<LoadDetail catalog={value} />} />
          <Route path="loads/:id/offers" element={<Offers catalog={value} />} />
          <Route path="bookings" element={<List catalog={value} booking />} />
          <Route path="bookings/:id" element={<Booking catalog={value} />} />
          <Route
            path="bookings/:id/status"
            element={<Trip catalog={value} />}
          />
          <Route
            path="*"
            element={<Navigate replace to={root + "/overview"} />}
          />
        </Routes>
      )}
    </main>
  );
}
export default function Portal() {
  const { grants } = useSession();
  return grants.global_roles.includes("customer") ? (
    <CustomerRoutes />
  ) : (
    <main className="wrap py-10">
      <p role="alert">A customer role is required.</p>
      <Link className="green" to="/dashboard">
        Back to workspace
      </Link>
    </main>
  );
}
