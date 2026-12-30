import { createContext, useContext, useRef, useState } from "react";
import { Modal } from "../components/Dialog";
import { api } from "../services/api";
import { money } from "../utils/format";

export const Scope = createContext(null);
export const useFleet = () => useContext(Scope);
export const short = (id) => "#" + id.slice(0, 8);
export const label = (s) => s.replaceAll("_", " ");
export const pkr = (x) => (x == null ? "Unknown" : money(x));
export const options = (values) => values.map((v) => [v, label(v)]);
export const pairs = (rows, show) => rows.map((row) => [row.id, show(row)]);
export function Input({
  title,
  name,
  choices,
  optional = false,
  value = "",
  ...props
}) {
  const field = {
    name,
    required: !optional,
    defaultValue: value ?? "",
    ...props,
  };
  return (
    <label>
      {title}
      {choices ? (
        <select {...field}>
          <option value="">Choose…</option>
          {choices.map(([id, text]) => (
            <option value={id} key={id}>
              {text}
            </option>
          ))}
        </select>
      ) : (
        <input {...field} />
      )}
    </label>
  );
}
export function Filter({ values, change, title = "Availability" }) {
  return (
    <select aria-label={title} onChange={(e) => change(e.target.value)}>
      <option value="">All · {title}</option>
      {values.map((v) => (
        <option key={v} value={v}>
          {label(v)}
        </option>
      ))}
    </select>
  );
}
export const reason = <Input name="reason" title="Reason" maxLength={500} />;
export function Action({
  title,
  path,
  method = "post",
  payload = (fields) => fields,
  done,
  primary,
  children,
  submit = "Save",
}) {
  const scope = useFleet();
  const [open, show] = useState(false),
    [error, set] = useState(""),
    [busy, wait] = useState(false);
  const retry = useRef({}),
    button = useRef(null);
  async function save(e) {
    e.preventDefault();
    if (busy) return;
    const fields = Object.fromEntries(new FormData(e.currentTarget));
    wait(true);
    set("");
    try {
      const data = payload({ ...fields });
      const url =
        (scope?.base || "") +
        (typeof path === "function" ? path(fields) : path);
      const signature = JSON.stringify([method, url, data]);
      if (retry.current.signature !== signature)
        retry.current = { signature, key: crypto.randomUUID() };
      const response = await api.request({
        method,
        url,
        data,
        headers: { "Idempotency-Key": retry.current.key },
      });
      if (!button.current) return;
      show(false);
      if (done) done(response.data);
      else scope.reload();
    } catch (err) {
      set(
        err instanceof RangeError
          ? err.message
          : {
              403: "Permission denied. Refresh your workspace.",
              404: "Record unavailable. Check that it belongs to this company.",
              409: "Conflict. Check for duplicate entries, overlapping reservations or changed status.",
              422: "Check required fields, dates, amounts and resource compatibility.",
            }[err.response?.status] ||
              "Save could not be confirmed. Retry unchanged to reuse the same request.",
      );
    } finally {
      wait(false);
    }
  }
  return (
    <>
      <button
        ref={button}
        className={primary ? "btn" : ""}
        onClick={() => {
          retry.current = {};
          set("");
          show(true);
        }}
      >
        {title}
      </button>
      {open && (
        <Modal title={title} close={() => !busy && show(false)}>
          <form className="cp-form" onSubmit={save}>
            {scope && (
              <p>
                {scope.personal
                  ? "Personal vehicles"
                  : scope.company.name + " · " + scope.role}
              </p>
            )}
            <fieldset disabled={busy}>{children}</fieldset>
            {error && <p role="alert">{error}</p>}
            <button className="btn" disabled={busy}>
              {busy ? "Saving…" : submit}
            </button>
          </form>
        </Modal>
      )}
    </>
  );
}
export const weightProps = {
  type: "number",
  min: "0.001",
  max: "999999999.999",
  step: "0.001",
};
export function Metrics({ rows }) {
  return (
    <dl className="fl-metrics">
      {rows.map(([k, v]) => (
        <div key={k}>
          <dt>{k}</dt>
          <dd>{v}</dd>
        </div>
      ))}
    </dl>
  );
}
