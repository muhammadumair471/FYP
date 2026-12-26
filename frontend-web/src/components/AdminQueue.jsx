import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { RefreshCw, ShieldCheck } from "lucide-react";
import { api } from "../services/api";
import { useSession } from "../hooks/useSession";
import "./admin.css";

const statuses = ["pending", "approved", "rejected"];
const write = (url, body) =>
  api.post(url, body, { headers: { "Idempotency-Key": crypto.randomUUID() } });
function failure(err) {
  return (
    {
      403: "You do not have permission to perform this review.",
      404: "This item is no longer available.",
      409: "This item changed or was already reviewed. Refresh the queue.",
      422: "Check your inputs and try again.",
    }[err.response?.status] || "Request failed. Refresh before retrying."
  );
}
function Decision({ url, row, onDone }) {
  const [decision, setDecision] = useState(""),
    [reason, setReason] = useState(""),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false);
  const remove = url === "/admin/loads";
  if (!remove && row.status !== "pending") return null;
  async function submit(e) {
    e.preventDefault();
    if (reason.trim().length < 3 || busy) return;
    setBusy(true);
    setError("");
    try {
      await write(
        url + "/" + row.id + (remove ? "/moderation" : "/decision"),
        remove
          ? { reason: reason.trim() }
          : { decision, reason: reason.trim() },
      );
      onDone(
        remove
          ? "Listing removed and active offers closed."
          : "Decision recorded in the audit log.",
      );
    } catch (err) {
      setError(failure(err));
      setBusy(false);
    }
  }
  if (!decision)
    return (
      <div className="review-actions">
        {remove ? (
          <button className="danger" onClick={() => setDecision("remove")}>
            Remove listing
          </button>
        ) : (
          <>
            <button className="accept" onClick={() => setDecision("approved")}>
              Approve
            </button>
            <button className="danger" onClick={() => setDecision("rejected")}>
              Reject
            </button>
          </>
        )}
      </div>
    );
  return (
    <form onSubmit={submit}>
      <label>
        Reason for{" "}
        {remove
          ? "removal"
          : decision === "approved"
            ? "approval"
            : "rejection"}
        <input
          required
          minLength={3}
          maxLength={500}
          placeholder="Record the basis without private details"
          value={reason}
          onChange={(e) => setReason(e.target.value)}
        />
      </label>
      {remove && <p>Removal will close all active offers on this listing.</p>}
      {error && <p role="alert">{error}</p>}
      <div className="review-actions">
        <button
          className={decision === "approved" ? "accept" : "danger"}
          disabled={busy || reason.trim().length < 3}
        >
          Confirm{" "}
          {remove
            ? "removal"
            : decision === "approved"
              ? "approval"
              : "rejection"}
        </button>
        <button
          type="button"
          disabled={busy}
          onClick={() => {
            setDecision("");
            setError("");
            setReason("");
          }}
        >
          Cancel
        </button>
      </div>
    </form>
  );
}

export default function AdminQueue({ url, mine = false }) {
  const [query] = useSearchParams();
  const loads = url === "/admin/loads",
    audit = url === "/admin/audit-logs";
  const [filter, setFilter] = useState(loads || audit || mine ? "" : "pending"),
    [cursor, setCursor] = useState(""),
    [data, setData] = useState(null),
    [error, setError] = useState(""),
    [version, setVersion] = useState(0),
    [message, setMessage] = useState("");
  const id = loads ? query.get("id") : null;
  function refresh(msg = "") {
    setMessage(msg);
    setCursor("");
    setVersion((v) => v + 1);
  }
  useEffect(() => {
    const ctrl = new AbortController();
    setData(null);
    setError("");
    const field = loads ? "goods_category" : audit ? "action" : "status";
    api
      .get(url, {
        params: {
          limit: 15,
          [field]: filter || undefined,
          id: id || undefined,
          cursor: cursor || undefined,
        },
        signal: ctrl.signal,
      })
      .then(({ data }) => {
        if (!ctrl.signal.aborted) setData(data);
      })
      .catch((err) => {
        if (!ctrl.signal.aborted) setError(failure(err));
      });
    return () => ctrl.abort();
  }, [url, id, filter, cursor, version]);
  const options = loads
    ? [
        "general",
        "food",
        "agriculture",
        "textiles",
        "machinery",
        "construction",
        "furniture",
        "electronics",
        "other",
      ]
    : audit
      ? ["admin.approved", "admin.rejected", "admin.removed"]
      : statuses;
  return (
    <div className="review-board">
      <div className="review-toolbar">
        <select
          aria-label="Filter queue"
          value={filter}
          onChange={(e) => {
            setFilter(e.target.value);
            refresh();
          }}
        >
          <option value="">
            {loads ? "All goods" : audit ? "All actions" : "All statuses"}
          </option>
          {options.map((v) => (
            <option key={v} value={v}>
              {v.split(".").at(-1)}
            </option>
          ))}
        </select>
        <button onClick={() => refresh()}>
          <RefreshCw size={16} />
          Refresh
        </button>
      </div>
      {id && (
        <Link className="green" to="/dashboard/admin/personal/loads">
          Show all listings
        </Link>
      )}
      {url === "/admin/documents" && (
        <p>
          Metadata review only. Approval does not certify file contents or grant
          fleet access.
        </p>
      )}
      {url === "/admin/reports" && (
        <p>
          Approving a complaint records the finding. Removing a listing requires
          a separate decision.
        </p>
      )}
      {message && <p role="status">{message}</p>}
      {error ? (
        <p role="alert">{error}</p>
      ) : !data ? (
        <p role="status">Loading records…</p>
      ) : (
        <>
          {!data.items.length && (
            <div className="empty">
              <ShieldCheck />
              <b>No matching records</b>
            </div>
          )}
          {data.items.map((row) => (
            <article key={row.id}>
              <div className="review-toolbar">
                <b>
                  {audit
                    ? row.action.replace("admin.", "") + " · " + row.target_type
                    : loads
                      ? row.goods_category + " · " + row.weight_kg + " kg"
                      : row.display_name}
                </b>
                {row.status && (
                  <span className={"review-state " + row.status}>
                    {row.status}
                  </span>
                )}
              </div>
              <time>
                {new Date(row.submitted_at || row.created_at).toLocaleString(
                  "en-PK",
                )}
              </time>
              {audit ? (
                <>
                  <p>{row.reason}</p>
                  <p>Actor {row.actor_id}</p>
                  <p>Target {row.target_id}</p>
                </>
              ) : (
                <>
                  <p>
                    {loads
                      ? "Pickup " + row.pickup_date
                      : row.subject_type.replaceAll("_", " ") +
                        " · " +
                        row.statement}
                  </p>
                  <small>Reference {row.id}</small>
                  {row.load_id && !mine && (
                    <Link
                      className="green"
                      to={"/dashboard/admin/personal/loads?id=" + row.load_id}
                    >
                      Inspect reported listing
                    </Link>
                  )}
                  {row.decision_reason && (
                    <p>Decision reason — {row.decision_reason}</p>
                  )}
                  {!mine && <Decision url={url} row={row} onDone={refresh} />}
                </>
              )}
            </article>
          ))}
          <div className="review-toolbar">
            {cursor && (
              <button onClick={() => setCursor("")}>First page</button>
            )}
            {data.next_cursor && (
              <button onClick={() => setCursor(data.next_cursor)}>
                Next page
              </button>
            )}
          </div>
        </>
      )}
    </div>
  );
}

export function ReviewRequests() {
  const { grants } = useSession();
  const [subject, setSubject] = useState("load"),
    [statement, setStatement] = useState(""),
    [load, setLoad] = useState(""),
    [error, setError] = useState(""),
    [version, setVersion] = useState(0),
    [busy, setBusy] = useState(false);
  const url = subject === "load" ? "/reports" : "/verifications";
  async function submit(e) {
    e.preventDefault();
    setBusy(true);
    setError("");
    const payload =
      subject === "load"
        ? { load_id: load.trim() }
        : subject === "transporter"
          ? { subject_type: subject }
          : { subject_type: "company", company_id: subject };
    try {
      await write(url, { ...payload, statement: statement.trim() });
      setStatement("");
      setLoad("");
      setVersion((v) => v + 1);
    } catch (err) {
      setError(failure(err));
    } finally {
      setBusy(false);
    }
  }
  return (
    <details className="review-board panel">
      <summary>Verification requests and shipment reports</summary>
      <form onSubmit={submit}>
        <label>
          Request type
          <select
            disabled={busy}
            value={subject}
            onChange={(e) => {
              setSubject(e.target.value);
              setError("");
              setStatement("");
            }}
          >
            <option value="load">Report a public shipment</option>
            {grants.global_roles.includes("transporter") && (
              <option value="transporter">Verify my transporter profile</option>
            )}
            {grants.memberships
              .filter((m) => m.roles.includes("owner"))
              .map((m) => (
                <option key={m.company_id} value={m.company_id}>
                  Verify company {m.company_id.slice(0, 8)}
                </option>
              ))}
          </select>
        </label>
        {subject === "load" && (
          <label>
            Public load ID
            <input
              required
              value={load}
              onChange={(e) => setLoad(e.target.value)}
            />
          </label>
        )}
        <label>
          Statement
          <input
            required
            minLength={3}
            maxLength={500}
            value={statement}
            onChange={(e) => setStatement(e.target.value)}
          />
        </label>
        <p>
          Exclude passwords, private addresses, financial details and identity
          numbers.
        </p>
        <button className="accept" disabled={busy}>
          Submit for review
        </button>
        {error && <p role="alert">{error}</p>}
      </form>
      <h2>My submissions</h2>
      <AdminQueue key={url + version} url={url} mine />
    </details>
  );
}
