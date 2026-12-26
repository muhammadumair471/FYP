import { useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { Bell, Check, RefreshCw, X } from "lucide-react";
import { useSession } from "../hooks/useSession";
import { api } from "../services/api";
import "./notifications.css";

export default function NotificationBell() {
  const { user, grants } = useSession();
  if (!user || !grants) return null;
  return <Inbox key={user.id} memberships={grants.memberships} />;
}

function Inbox({ memberships }) {
  const dialog = useRef(null);
  const [open, setOpen] = useState(false),
    [scope, setScope] = useState(""),
    [names, setNames] = useState({});
  const [counts, setCounts] = useState({}),
    [refresh, setRefresh] = useState(0);
  const scopes = ["", ...memberships.map((m) => m.company_id)];
  const key = JSON.stringify(scopes);
  useEffect(() => {
    const controller = new AbortController();
    const signal = controller.signal;
    const ids = JSON.parse(key);
    async function poll() {
      try {
        const pairs = await Promise.all(
          ids.map(async (id) => {
            const { data } = await api.get("/notifications/unread-count", {
              params: id ? { company_id: id } : {},
              signal,
            });
            return [id, data.unread_count];
          }),
        );
        if (!signal.aborted) setCounts(Object.fromEntries(pairs));
      } catch {
        if (!signal.aborted) setCounts({});
      }
    }
    poll();
    const timer = setInterval(() => {
      if (!document.hidden) poll();
    }, 60000);
    return () => {
      controller.abort();
      clearInterval(timer);
    };
  }, [key, refresh, open]);
  useEffect(() => {
    if (!open || !memberships.length) return;
    const ctrl = new AbortController();
    api
      .get("/companies", { params: { limit: 100 }, signal: ctrl.signal })
      .then(({ data }) => {
        if (!ctrl.signal.aborted)
          setNames(Object.fromEntries(data.items.map((c) => [c.id, c.name])));
      })
      .catch(() => setNames({}));
    return () => ctrl.abort();
  }, [open, memberships]);
  const total = Object.values(counts).reduce((n, v) => n + v, 0);
  const reload = () => setRefresh((x) => x + 1);
  return (
    <>
      <button
        type="button"
        className="notice-bell"
        aria-label={
          total ? "Notifications, " + total + " unread" : "Notifications"
        }
        onClick={() => {
          setOpen(true);
          dialog.current.showModal();
        }}
      >
        <Bell size={21} />
        {total > 0 && <span>{total > 99 ? "99+" : total}</span>}
      </button>
      {createPortal(
        <dialog
          className="notice-dialog"
          ref={dialog}
          aria-labelledby="notice-heading"
          onClose={() => setOpen(false)}
        >
          <div className="between">
            <h2 id="notice-heading">Notifications</h2>
            <button
              aria-label="Close notifications"
              onClick={() => dialog.current.close()}
            >
              <X />
            </button>
          </div>
          {open && (
            <>
              <div className="notice-controls">
                <select
                  aria-label="Inbox"
                  value={scope}
                  onChange={(e) => setScope(e.target.value)}
                >
                  {scopes.map((id) => (
                    <option key={id} value={id}>
                      {id
                        ? names[id] || "Company " + id.slice(0, 8)
                        : "Personal"}
                      {counts[id] != null ? " (" + counts[id] + " unread)" : ""}
                    </option>
                  ))}
                </select>
                <button onClick={reload} aria-label="Refresh notifications">
                  <RefreshCw size={18} />
                </button>
              </div>
              <Messages
                key={scope}
                scope={scope}
                refresh={refresh}
                reload={reload}
              />
            </>
          )}
        </dialog>,
        document.body,
      )}
    </>
  );
}

function Messages({ scope, refresh, reload }) {
  const [page, setPage] = useState(null),
    [cursor, setCursor] = useState(""),
    [error, setError] = useState(false),
    [busy, setBusy] = useState(false);
  useEffect(() => {
    const ctrl = new AbortController();
    setError(false);
    setPage(null);
    api
      .get("/notifications", {
        params: {
          company_id: scope || undefined,
          cursor: cursor || undefined,
          limit: 12,
        },
        signal: ctrl.signal,
      })
      .then(({ data }) => {
        if (!ctrl.signal.aborted) setPage(data);
      })
      .catch(() => {
        if (!ctrl.signal.aborted) setError(true);
      });
    return () => ctrl.abort();
  }, [scope, cursor, refresh]);
  async function mark(id) {
    setBusy(true);
    try {
      await api.post("/notifications/" + id + "/read", null, {
        headers: { "Idempotency-Key": crypto.randomUUID() },
      });
      reload();
    } catch {
      setError(true);
    } finally {
      setBusy(false);
    }
  }
  if (error)
    return (
      <p role="alert">
        Inbox unavailable.{" "}
        <button
          onClick={() => {
            setCursor("");
            reload();
          }}
        >
          Try again
        </button>
      </p>
    );
  if (!page) return <p role="status">Loading notifications…</p>;
  return (
    <>
      {page.items.length === 0 && <p>No notifications yet.</p>}
      <ul>
        {page.items.map((item) => (
          <li key={item.id} className={item.read_at ? "" : "unread"}>
            <div>{item.message}</div>
            <div className="between">
              <time dateTime={item.created_at}>
                {new Date(item.created_at).toLocaleString("en-PK", {
                  dateStyle: "medium",
                  timeStyle: "short",
                })}
              </time>
              {item.read_at ? (
                <span>Read</span>
              ) : (
                <button disabled={busy} onClick={() => mark(item.id)}>
                  <Check size={15} />
                  Mark as read
                </button>
              )}
            </div>
          </li>
        ))}
      </ul>
      <div className="between">
        {cursor && <button onClick={() => setCursor("")}>Newest</button>}
        {page.next_cursor && (
          <button onClick={() => setCursor(page.next_cursor)}>Older</button>
        )}
      </div>
    </>
  );
}
