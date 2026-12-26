import { useEffect, useState } from "react";
import { Link, useLocation, useParams } from "react-router-dom";
import {
  ArrowUpRight,
  ChevronRight,
  LayoutDashboard,
  RefreshCw,
  Inbox,
  UserRound,
} from "lucide-react";
import { useSession } from "../hooks/useSession";
import { workspaces } from "../routes/workspaces";
import { api, loadProfile } from "../services/api";
import AdminQueue, { ReviewRequests } from "../components/AdminQueue";
import { money } from "../utils/format";

function Resource({ item }) {
  const [data, setData] = useState(null),
    [error, setError] = useState(""),
    [attempt, retry] = useState(0),
    [cursor, setCursor] = useState("");
  const headers = JSON.stringify(item.headers);
  useEffect(() => {
    const controller = new AbortController();
    setError("");
    setData(null);
    api
      .get(item.url, {
        headers: JSON.parse(headers),
        params: cursor ? { cursor } : undefined,
        signal: controller.signal,
      })
      .then((r) => {
        if (!controller.signal.aborted) setData(r.data);
      })
      .catch((err) => {
        if (!controller.signal.aborted)
          setError(
            [403, 404].includes(err.response?.status)
              ? "You no longer have access to this section. Refresh your roles."
              : "Unable to load this section. Please try again.",
          );
      });
    return () => controller.abort();
  }, [item.url, headers, attempt, cursor]);
  if (error)
    return (
      <>
        <p role="alert">{error}</p>
        <button className="green" onClick={() => retry((n) => n + 1)}>
          Retry
        </button>
      </>
    );
  if (!data) return <p role="status">Loading {item.name.toLowerCase()}…</p>;
  if (!data.items)
    return (
      <dl>
        {["Revenue", "Expenses", "Profit"].map((k) => (
          <div key={k}>
            <dt>{k}</dt>
            <dd>
              {data[k.toLowerCase() + "_pkr"] == null
                ? "Awaiting finalized trips"
                : money(data[k.toLowerCase() + "_pkr"])}
            </dd>
          </div>
        ))}
        <div>
          <dt>Incomplete trips</dt>
          <dd>{data.incomplete_count}</dd>
        </div>
      </dl>
    );
  if (!data.items.length)
    return (
      <div className="empty">
        <Inbox />
        <b>No records yet</b>
        <p>New records for this workspace will appear here.</p>
      </div>
    );
  return (
    <>
      <ul>
        {data.items.map((row) => (
          <li key={row.id}>
            <div>
              <b>
                {row.registration ||
                  row.full_name ||
                  row.goods_type ||
                  row.goods_category ||
                  row.kind ||
                  item.name}
              </b>
              <p>
                #{row.id?.slice(0, 8)}{" "}
                {row.weight_kg && "· " + row.weight_kg + " kg"}
              </p>
            </div>
            <div>
              {row.status?.replaceAll("_", " ")}
              {(row.price_pkr || row.agreed_pkr || row.amount_pkr) && (
                <p>
                  {money(row.price_pkr || row.agreed_pkr || row.amount_pkr)}
                </p>
              )}
            </div>
          </li>
        ))}
      </ul>
      <div className="between">
        {cursor && <button onClick={() => setCursor("")}>First page</button>}
        {data.next_cursor && (
          <button className="green" onClick={() => setCursor(data.next_cursor)}>
            Next page
          </button>
        )}
      </div>
    </>
  );
}

export default function Workspace({ profile = false }) {
  const session = useSession(),
    { user } = session,
    groups = workspaces(session);
  const [names, setNames] = useState({});
  const { pathname } = useLocation(),
    { role } = useParams();
  const selected = groups.find((g) => g.items.some((i) => i.href === pathname)),
    item = selected?.items.find((i) => i.href === pathname);
  useEffect(() => {
    if (!session.grants.memberships.length) return;
    const ctrl = new AbortController();
    api
      .get("/companies", { params: { limit: 100 }, signal: ctrl.signal })
      .then(({ data }) =>
        setNames(Object.fromEntries(data.items.map((c) => [c.id, c.name]))),
      )
      .catch(() => {
        /* Show company IDs when names are unavailable. */
      });
    return () => ctrl.abort();
  }, [session]);
  const scope = (g) =>
    g.company
      ? names[g.company] || "Company " + g.company.slice(0, 8)
      : "Personal";
  const title = profile
    ? "My profile"
    : role
      ? item?.name || "Access unavailable"
      : "Your workspace";
  return (
    <main className="workspace wrap">
      <aside aria-label="Workspace navigation">
        <Link className={!role && !profile ? "chosen" : ""} to="/dashboard">
          <LayoutDashboard />
          Overview
        </Link>
        {groups.map((g) => (
          <section key={g.root}>
            <h3>
              <g.Icon />
              {g.label}
            </h3>
            {g.company && <small>{scope(g)}</small>}
            {g.items.map((i) => (
              <Link
                aria-current={item === i ? "page" : undefined}
                className={item === i ? "chosen" : ""}
                key={i.href}
                to={i.href}
              >
                {i.name}
              </Link>
            ))}
          </section>
        ))}
        <Link to="/dashboard/companies">Companies and invitations</Link>
        <Link to="/profile" className={profile ? "chosen" : ""}>
          <UserRound />
          My profile
        </Link>
        <Link to="/demo/activity">
          Demo activity <ArrowUpRight />
        </Link>
      </aside>
      <section className="workspace-body">
        <div className="between">
          <p className="eyebrow">
            {selected
              ? selected.label + " · " + scope(selected)
              : "Dispatch AI"}
          </p>
          <button className="refresh" onClick={loadProfile}>
            <RefreshCw />
            Refresh roles
          </button>
        </div>
        <h1>{title}</h1>
        {profile ? (
          <>
            <dl className="panel">
              {[
                ["Full name", user.full_name],
                ["Email", user.email],
                ["Phone", user.phone || "Not provided"],
                [
                  "Roles",
                  Array.from(new Set(groups.map((g) => g.label))).join(", "),
                ],
              ].map(([title, value]) => (
                <div key={title}>
                  <dt>{title}</dt>
                  <dd>{value}</dd>
                </div>
              ))}
            </dl>
            <ReviewRequests />
          </>
        ) : role ? (
          <div className="panel">
            {item && role === "admin" ? (
              <AdminQueue key={pathname} url={item.url} />
            ) : item ? (
              <Resource key={pathname} item={item} />
            ) : (
              <p role="alert">
                This section is unavailable for your account.{" "}
                <Link className="green" to="/dashboard">
                  Return to overview
                </Link>
              </p>
            )}
          </div>
        ) : (
          <>
            <p>Welcome, {user.full_name}. Choose a workspace to get started.</p>
            <div className="workspace-cards">
              {groups.map((g) => (
                <section key={g.root} className="panel">
                  <g.Icon />
                  <h2>{g.label}</h2>
                  <p>{scope(g)}</p>
                  {g.items.map((i) => (
                    <Link key={i.href} to={i.href}>
                      {i.name}
                      <ChevronRight />
                    </Link>
                  ))}
                </section>
              ))}
            </div>
          </>
        )}
      </section>
    </main>
  );
}
