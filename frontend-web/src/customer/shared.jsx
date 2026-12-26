import { useEffect, useState, useRef } from "react";
import { ArrowRight, PackageOpen } from "lucide-react";
import { api } from "../services/api";
import { Modal } from "../components/Dialog";
export const root = "/dashboard/customer/personal";
export const pk = (value) =>
  value
    ? new Intl.DateTimeFormat("en-GB", {
        timeZone: "Asia/Karachi",
        dateStyle: "medium",
        timeStyle: "short",
      }).format(new Date(value)) + " PKT"
    : "Not specified";
export const get = (path, signal) =>
  api.get(path, { signal }).then((r) => r.data);
export const post = (path, data, key) =>
  api
    .post(path, data, { headers: { "Idempotency-Key": key } })
    .then((r) => r.data);
export async function all(path, signal) {
  const items = [];
  let cursor;
  do {
    const { data } = await api.get(path, {
      params: { limit: 100, cursor },
      signal,
    });
    items.push(...data.items);
    cursor = data.next_cursor;
  } while (cursor);
  return items;
}
export function problem(e) {
  const code = e.response?.data?.error?.code;
  if (code === "OFFER_STALE")
    return "The offer changed. Close and refresh before accepting.";
  if (code === "LOAD_ALREADY_BOOKED")
    return "Already booked. Refresh to view the booking.";
  return (
    {
      403: "Permission denied.",
      404: "This record is unavailable.",
      409: "The record changed or is no longer eligible. Refresh and review it.",
      413: "Photo too large.",
      415: "Choose a valid JPEG or PNG image.",
      422: "Check the fields, pickup window and photo limits.",
    }[e.response?.status] ||
    "Unable to complete the request. Check your connection and retry."
  );
}
export function useData(fetcher, key = "") {
  const [result, set] = useState({}),
    [version, bump] = useState(0);
  const reload = () => bump((v) => v + 1);
  useEffect(() => {
    const ctrl = new AbortController();
    set({});
    fetcher(ctrl.signal)
      .then((value) => {
        if (!ctrl.signal.aborted) set({ value, key });
      })
      .catch((err) => {
        if (!ctrl.signal.aborted) set({ error: problem(err), key });
      });
    return () => ctrl.abort();
  }, [key, version]);
  const { value, error } = result.key === key ? result : {};
  return {
    value,
    reload,
    notice: error ? (
      <div className="cp-box" role="alert">
        {error} <button onClick={reload}>Retry</button>
      </div>
    ) : !value ? (
      <p role="status">Loading…</p>
    ) : null,
  };
}
export function Empty({ children }) {
  return (
    <div className="cp-empty">
      <PackageOpen />
      {children}
    </div>
  );
}
export function Badge({ state }) {
  return (
    <span className={"cp-state " + state}>{state.replaceAll("_", " ")}</span>
  );
}
// Stable load-0 and load-1 IDs in backend/scripts/seed_demo.py.
export function Seed({ id }) {
  return [
    "f7fcfa5c-8da3-504c-b42a-0efe51104244",
    "14d38b4d-f77f-575f-bddf-e8e14299bdd5",
  ].includes(id) ? (
    <span className="cp-state">Demo · fictional shipment and rates</span>
  ) : null;
}
export function RouteName({ load, catalog }) {
  const city = (id) =>
    catalog.cities.find((c) => c.id === id)?.city ||
    (id ? "Unknown city" : "Map location");
  return (
    <div className="cp-route">
      {city(load.pickup_id)} <ArrowRight /> {city(load.destination_id)}
    </div>
  );
}
export function Confirm({
  title,
  children,
  submit,
  label,
  danger = false,
  reason = false,
  close,
}) {
  const [busy, setBusy] = useState(false),
    [error, setError] = useState("");
  const retry = useRef({});
  async function act(e) {
    e.preventDefault();
    if (busy) return;
    const text = new FormData(e.currentTarget).get("reason")?.trim();
    if (reason && !text) return setError("Enter a reason.");
    if (!retry.current.key || retry.current.text !== text)
      retry.current = { text, key: crypto.randomUUID() };
    setBusy(true);
    setError("");
    try {
      await submit(retry.current.key, text);
      close();
    } catch (err) {
      setError(problem(err));
      setBusy(false);
    }
  }
  return (
    <Modal
      title={title}
      close={() => {
        if (!busy) close();
      }}
    >
      <form onSubmit={act}>
        {children}
        {reason && (
          <label>
            Reason
            <textarea name="reason" required maxLength={500} disabled={busy} />
          </label>
        )}
        {error && <p role="alert">{error}</p>}
        <button
          className={"btn " + (danger ? "cp-danger" : "")}
          disabled={busy}
        >
          {busy ? "Saving…" : label}
        </button>
        <button type="button" disabled={busy} onClick={close}>
          Go back
        </button>
      </form>
    </Modal>
  );
}
