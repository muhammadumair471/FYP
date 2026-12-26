import { Link, useLocation } from "react-router-dom";
import { ArrowRight, Truck, MoveRight, Package, Weight } from "lucide-react";
import { useDemo } from "../hooks/useDemo";
import { money, display } from "../utils/format";
import { date } from "../market";
import RouteSearch from "../components/RouteSearch";
export default function LoadBoard({ home = false, mine = false }) {
  const { db, user, dashboard, open } = useDemo();
  const { pathname, search } = useLocation();
  const params = new URLSearchParams(search);
  const results = db.loads.filter((l) =>
    mine
      ? user && (l.owner === user.id || l.offers.some((o) => o.id === user.id))
      : !l.booking &&
        l.date >= date() &&
        ["from", "to", "truck"].every((k) =>
          l[k]
            .toLowerCase()
            .includes((params.get(k) || "").trim().toLowerCase()),
        ),
  );
  return (
    <main className="wrap">
      {!mine && <RouteSearch key={pathname + search} params={params} />}
      <div className="between heading">
        <h2 className="flex items-center gap-3">
          <span>
            {mine ? dashboard : home ? "Latest loads" : "Available loads"}
          </span>
          <span className="text-xs font-bold rounded-md border border-slate-200 bg-white px-2 py-1 tracking-normal text-slate-600">
            Demo
          </span>
        </h2>
        {home ? (
          <Link to="/loads">
            View all loads <ArrowRight />
          </Link>
        ) : mine && user?.role === "Customer" ? (
          <button onClick={() => open("post")}>+ Demo load</button>
        ) : (
          <Link to="/loads">{search ? "Clear filters" : "All loads"}</Link>
        )}
      </div>
      <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-5">
        {results.slice(0, home ? 3 : undefined).map((l) => (
          <button className="card" key={l.id} onClick={() => open(l.id)}>
            <div className="between">
              <small>
                <Truck />
                {l.truck}
              </small>
              <span>
                {l.booking
                  ? "Booked"
                  : l.date < date()
                    ? "Expired"
                    : mine && l.owner === user.id
                      ? l.offers.length + " offers"
                      : display(l.date)}
              </span>
            </div>
            <strong>
              {l.from}
              <MoveRight />
              {l.to}
            </strong>
            <div className="flex items-center gap-2">
              <Package />
              {l.goods} <b>·</b>
              <Weight />
              {Number(l.kg).toLocaleString("en-US")} kg
            </div>
            <div className="between foot">
              {money(l.booking?.price || l.budget)}
              <span>
                View details <ArrowRight />
              </span>
            </div>
          </button>
        ))}
      </div>
      {!results.length && (
        <p className="py-10">
          {mine ? "No activity yet." : "No open loads match this route."}{" "}
          <Link className="green" to="/loads">
            Browse all loads
          </Link>
        </p>
      )}
      <footer>Dispatch AI · Local demo with sample freight listings</footer>
    </main>
  );
}
