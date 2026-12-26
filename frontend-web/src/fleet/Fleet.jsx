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
import { Expenses, Reports, FinalTotals } from "./Finance";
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
      overview: [],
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
  const { company, owner, root, base } = useFleet();
  return (
    <>
      <h2>Operations · current snapshot</h2>
      <div className="fl-snapshot">
        <Snapshot name="vehicles" title="Available trucks" />
        <Snapshot name="drivers" title="Available drivers" />
        <Snapshot name="jobs" title="Pending loads" />
        <Schedule root={root} />
      </div>
      <p>
        Availability uses recorded status. Dispatch checks dates and
        reservations. Pending loads count open internal jobs.
      </p>
      {owner && <FinalTotals base={base} query="" />}
      <div>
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
    </>
  );
}

function useSnapshot(name) {
  const { base, company } = useFleet();
  return useData(
    async (signal) => {
      const rows = await all(base + "/" + name, signal);
      if (rows.some((row) => row.company_id && row.company_id !== company.id))
        throw Error("Scope mismatch");
      return rows;
    },
    base + "/" + name,
  );
}

function Snapshot({ name, title }) {
  const { value, notice } = useSnapshot(name);
  const jobs = name === "jobs";
  const count = value?.filter(
    (r) => r.status === (jobs ? "open" : "available"),
  ).length;
  return notice ? (
    <section>
      <h3>{title}</h3>
      {notice}
    </section>
  ) : (
    <Metrics rows={[[title, jobs ? count : count + " / " + value.length]]} />
  );
}

function Schedule({ root }) {
  const { value: trips, notice } = useSnapshot("trips");
  if (notice)
    return (
      <section className="fl-schedule">
        <h3>Trip status</h3>
        {notice}
      </section>
    );
  const open = trips
    .filter((t) => !["delivered", "cancelled", "closed"].includes(t.status))
    .sort((a, b) => Date.parse(a.start_at) - Date.parse(b.start_at));
  const completed = trips.filter((t) =>
    ["delivered", "closed"].includes(t.status),
  );
  const counts = new Map();
  for (const t of trips) counts.set(t.status, (counts.get(t.status) || 0) + 1);
  return (
    <section className="fl-schedule">
      <Metrics
        rows={[
          ["Active trips", open.length],
          ["Completed trips · all time", completed.length],
        ]}
      />
      <div className="cp-grid">
        <div className="cp-box">
          <h2>Trip status · {trips.length}</h2>
          {!trips.length && <Empty>No trips yet</Empty>}
          {[...counts].map(([state, n]) => (
            <div key={state} className="fl-bar">
              <span>{label(state)}</span>
              <progress
                max={trips.length}
                value={n}
                aria-label={label(state)}
              />
              <b>{n}</b>
            </div>
          ))}
        </div>
        <div className="cp-box">
          <div className="cp-between">
            <h2>Active schedule</h2>
            <Link to={root + "/trips"}>Dispatch board →</Link>
          </div>
          {!open.length && <Empty>No active trips</Empty>}
          {open.slice(0, 5).map((t) => (
            <Link key={t.id} to={root + "/trips/" + t.id} className="cp-row">
              <b>
                {short(t.id)} · {label(t.status)}
              </b>
              {pk(t.start_at)}
            </Link>
          ))}
        </div>
      </div>
    </section>
  );
}
