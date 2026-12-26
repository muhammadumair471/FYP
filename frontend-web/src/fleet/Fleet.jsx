import {
  Link,
  NavLink,
  useParams,
  useLocation,
  Navigate,
} from "react-router-dom";
import { RefreshCw, Building2 } from "lucide-react";
import { useSession } from "../hooks/useSession";
import { workspaces } from "../routes/workspaces";
import { all, get, useData, Empty, pk } from "../customer/shared";
import { Scope, useFleet, Metrics, label, short } from "./shared";
import { Team, CompanyForm } from "./Team";
import Assets from "./Assets";
import { Board, Trip } from "./Dispatch";
import { Expenses, Reports } from "./Finance";
import "../customer/portal.css";
import "./fleet.css";

export default function Fleet() {
  const session = useSession(),
    { role, scope, "*": view } = useParams(),
    { pathname } = useLocation();
  const group = workspaces(session).find(
    (g) => g.role === role && g.company === scope,
  );
  const [page, id, extra] = view.split("/");
  if (group && ["jobs", "assignments"].includes(page))
    return <Navigate replace to={group.root + "/trips"} />;
  const item = group?.items.find((i) => i.url.endsWith("/" + page));
  if (!group || !item || extra != null || (id && page !== "trips"))
    return (
      <main className="wrap py-10">
        <p role="alert">Access unavailable for this company and role.</p>
        <Link to="/dashboard">Return to workspace</Link>
      </main>
    );

  return (
    <Panel
      key={session.user.id + pathname}
      group={group}
      title={id ? "Trip details" : item.name}
      page={page}
      id={id}
    />
  );
}
function Panel({ group, title, page, id }) {
  const { company: cid, role, root, items } = group,
    owner = role === "owner",
    base = "/companies/" + cid;
  const { value, notice, reload } = useData(async (signal) => {
    const company = await get(base, signal);
    if (company.id !== cid) throw Error("Company mismatch");
    const paths = {
      overview: ["vehicles", "drivers", "trips", "jobs"],
      vehicles: ["vehicles"],
      drivers: owner ? ["drivers", "members"] : ["drivers"],
      trips: id
        ? ["jobs", "vehicles", "drivers", "assignments", "expenses"]
        : ["jobs", "trips", "assignments"],
      expenses: ["expenses", "trips"],
      profit: [],
      members: ["members"],
    }[page];
    const data = {};
    const requests = paths.map(async (name) => {
      const filter =
        id && ["assignments", "expenses"].includes(name)
          ? "?trip_id=" + encodeURIComponent(id)
          : "";
      const rows = await all(base + "/" + name + filter, signal);
      if (rows.some((r) => r.company_id && r.company_id !== cid))
        throw Error("Scope mismatch");
      data[name] = rows;
    });
    if (page === "vehicles" || page === "trips") {
      requests.push(
        all("/locations", signal).then((rows) => (data.cities = rows)),
        all("/vehicle-categories", signal).then(
          (rows) => (data.categories = rows),
        ),
      );
    }
    if (id) {
      const path = base + "/trips/" + encodeURIComponent(id);
      requests.push(
        get(path, signal).then((r) => {
          if (r.company_id !== cid || r.id !== id)
            throw Error("Scope mismatch");
          data.trip = r;
        }),
        all(path + "/events", signal).then((rows) => (data.events = rows)),
      );
      if (owner)
        requests.push(
          get(path + "/profit", signal).then((r) => (data.report = r)),
        );
    }
    await Promise.all(requests);
    return { ...data, company };
  });
  const View = {
    overview: Overview,
    vehicles: Assets,
    drivers: Assets,
    trips: id ? Trip : Board,
    expenses: Expenses,
    profit: Reports,
    members: Team,
  }[page];
  return (
    <main className="customer wrap fleet">
      <header className="fl-banner">
        <Building2 />
        <div>
          <strong>{value?.company.name || "Private fleet"}</strong>
          <p>
            {owner ? "Fleet owner" : "Dispatcher"} · Company {short(cid)}
          </p>
        </div>
        <Link to="/dashboard">Switch workspace</Link>
      </header>
      <div className="fl-links" role="navigation" aria-label="Fleet navigation">
        {items.map((i) => (
          <NavLink key={i.href} to={i.href}>
            {i.name}
          </NavLink>
        ))}
      </div>
      <div className="cp-between">
        <h1>{title}</h1>
        <button onClick={reload}>
          <RefreshCw size={17} /> Refresh
        </button>
      </div>
      {notice || (
        <Scope.Provider value={{ ...value, root, role, owner, base, reload }}>
          <View page={page} />
        </Scope.Provider>
      )}
    </main>
  );
}
function Overview() {
  const { company, vehicles, drivers, trips, jobs, owner, root } = useFleet();
  const ready = (rows) =>
    rows.filter((r) => r.status === "available").length + " / " + rows.length;
  const open = trips
    .filter((t) => !["delivered", "cancelled", "closed"].includes(t.status))
    .sort((a, b) => Date.parse(a.start_at) - Date.parse(b.start_at));
  const counts = new Map();
  for (const t of trips) counts.set(t.status, (counts.get(t.status) || 0) + 1);
  return (
    <>
      <Metrics
        rows={[
          ["Available vehicles", ready(vehicles)],
          ["Available drivers", ready(drivers)],
          ["Open jobs", jobs.filter((j) => j.status === "open").length],
          ["Active trips", open.length],
        ]}
      />
      <p>
        Availability reflects recorded status. Dispatch checks service dates and
        reservations.
      </p>
      <div className="cp-grid">
        <section className="cp-box">
          <h2>Trip status · {trips.length}</h2>
          {!trips.length ? (
            <Empty>No trips yet</Empty>
          ) : (
            [...counts].map(([state, n]) => (
              <div key={state} className="fl-bar">
                <span>{label(state)}</span>
                <progress
                  max={trips.length}
                  value={n}
                  aria-label={label(state)}
                />
                <b>{n}</b>
              </div>
            ))
          )}
        </section>
        <section className="cp-box">
          <h2>Company profile</h2>
          <p>
            {company.name} · {company.verification_status}
          </p>
          <p>
            {company.operating_areas.join(", ") || "No operating areas listed"}
          </p>
          <p>
            {company.contact_email} {company.contact_phone}
          </p>
          <p>{company.address}</p>
          {owner && <CompanyForm company={company} />}
        </section>
      </div>
      <div className="cp-between">
        <h2>Active schedule</h2>
        <Link to={root + "/trips"}>Dispatch board →</Link>
      </div>
      {open.length ? (
        <div className="cp-box">
          {open.slice(0, 5).map((t) => (
            <Link key={t.id} to={root + "/trips/" + t.id} className="cp-row">
              <b>
                {short(t.id)} · {label(t.status)}
              </b>
              {pk(t.start_at)}
            </Link>
          ))}
        </div>
      ) : (
        <Empty>No active trips</Empty>
      )}
    </>
  );
}
