import { api } from "../services/api";
import { useState } from "react";
import { Link } from "react-router-dom";
import { Badge, Empty, get, pk, useData } from "../customer/shared";
import {
  Action,
  Filter,
  Input,
  Metrics,
  pairs,
  pkr,
  reason,
  short,
  useFleet,
} from "./shared";

const types = {
  fuel: "Fuel",
  driver: "Driver payment",
  tolls: "Tolls",
  maintenance: "Maintenance",
  handling: "Loading / unloading",
  lodging: "Lodging",
  empty_return: "Empty return",
  other: "Other",
};
const editable = (t) => !["cancelled", "closed"].includes(t.status);
function Entry({ row }) {
  const { trip, trips } = useFleet();
  const available = trip ? [trip] : trips.filter(editable);
  if (!row && (!available.length || !editable(available[0])))
    return <p>No editable trip selected</p>;
  return (
    <Action
      title={row ? "Correct expense" : "Add expense"}
      primary={!row}
      path={(f) =>
        row
          ? "/expenses/" + row.id + "/corrections"
          : "/trips/" + (trip?.id || f.trip_id) + "/expenses"
      }
      payload={(f) => {
        delete f.trip_id;
        if (!f.notes) delete f.notes;
        return f;
      }}
    >
      {!row && !trip && (
        <Input
          title="Trip"
          name="trip_id"
          choices={pairs(
            available,
            (t) => short(t.id) + " · " + pk(t.start_at),
          )}
        />
      )}
      <Input
        title="Category"
        name="kind"
        choices={Object.entries(types)}
        value={row?.kind}
      />
      <Input
        title="Amount (PKR)"
        name="amount_pkr"
        type="number"
        min="0.01"
        step="0.01"
        value={row?.amount_pkr}
      />
      <Input
        title="Expense date"
        name="incurred_on"
        type="date"
        value={row?.incurred_on}
      />
      <Input
        title="Notes (optional)"
        name="notes"
        optional
        maxLength={1000}
        value={row?.notes}
      />
      {row && reason}
    </Action>
  );
}
export function Expenses() {
  const { expenses, trip, trips, owner, root } = useFleet(),
    [status, set] = useState("");
  const rows = expenses.filter((e) => !status || e.status === status);
  return (
    <>
      <div className="cp-between">
        <h2>
          {trip ? "Trip expenses" : "Ledger"} · {rows.length}
        </h2>
        <div className="cp-actions">
          <Filter
            title="Expense status"
            change={set}
            values={["pending", "approved", "rejected", "superseded"]}
          />
          <Entry />
        </div>
      </div>
      {rows.length ? (
        <div className="cp-box">
          {rows.map((e) => {
            const t = trip || trips.find((r) => r.id === e.trip_id);
            return (
              <div key={e.id} className="cp-row">
                <div>
                  <b>
                    {types[e.kind]} · {pkr(e.amount_pkr)}
                  </b>
                  <p>
                    {e.incurred_on} ·{" "}
                    <Link to={root + "/trips/" + e.trip_id}>
                      Trip {short(e.trip_id)}
                    </Link>{" "}
                    · Recorded by {short(e.submitted_by)}
                  </p>
                  <p>{e.notes}</p>
                  {e.decision_reason && <p>Review · {e.decision_reason}</p>}
                </div>
                <div className="cp-actions">
                  <Badge state={e.status} />
                  {t && editable(t) && e.status !== "superseded" && (
                    <>
                      <Entry row={e} />
                      {owner && e.status === "pending" && (
                        <Action
                          title="Review"
                          path={"/expenses/" + e.id + "/decision"}
                        >
                          <b>
                            {types[e.kind]} · {pkr(e.amount_pkr)}
                          </b>
                          <Input
                            title="Decision"
                            name="decision"
                            choices={[
                              ["approved", "Approve"],
                              ["rejected", "Reject"],
                            ]}
                          />
                          {reason}
                        </Action>
                      )}
                    </>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      ) : (
        <Empty>
          No expenses recorded for this selection. Missing costs are unknown.
        </Empty>
      )}
    </>
  );
}
function Figures({ report: r }) {
  return (
    <Metrics
      rows={[
        ["Revenue", pkr(r.revenue_pkr)],
        ["Recorded expenses", pkr(r.expenses_pkr)],
        ["Net profit", pkr(r.net_profit_pkr ?? r.profit_pkr)],
        [
          "Margin",
          r.margin_percent == null ? "Unknown" : r.margin_percent + "%",
        ],
      ]}
    />
  );
}
export function TripReport() {
  const { base, trip } = useFleet(),
    path = "/trips/" + trip.id;
  const { value: r, notice } = useData(
    (signal) => get(base + path + "/profit", signal),
    base + path,
  );
  if (notice)
    return (
      <section>
        <h2>Trip profit</h2>
        {notice}
      </section>
    );
  return (
    <section>
      <h2>
        {r.status === "incomplete"
          ? "Incomplete estimate"
          : r.status === "final"
            ? "Final actuals"
            : "Certified actuals"}
      </h2>
      <Figures report={r} />
      <p>
        Approved {pkr(r.approved_pkr)} · Pending {pkr(r.pending_pkr)}
      </p>
      {Object.entries(r.breakdown_pkr).map(([k, v]) => (
        <p key={k}>
          {types[k]} · {pkr(v)}
        </p>
      ))}
      {r.warnings.map((w) => (
        <p key={w}>{w}</p>
      ))}
      {trip.status === "delivered" &&
        (!r.certified_at ? (
          <Action
            title="Certify expenses"
            path={path + "/certify"}
            payload={() => undefined}
            submit="Certify"
          >
            Confirm all expenses are complete, including any intentional zero
            cost.
          </Action>
        ) : (
          <Action
            title="Close trip"
            path={path + "/close"}
            payload={() => undefined}
          >
            Finalize this trip and include it in fleet totals?
          </Action>
        ))}
      {trip.status === "closed" && (
        <Action title="Reopen trip" path={path + "/reopen"}>
          {reason}
        </Action>
      )}
    </section>
  );
}
export function Reports() {
  const { base } = useFleet();
  const [query, set] = useState("");
  const [invalid, mark] = useState(false);
  return (
    <>
      <form
        className="cp-box cp-form"
        onSubmit={(e) => {
          e.preventDefault();
          const params = new URLSearchParams(
            [...new FormData(e.currentTarget)].filter(([, v]) => v),
          );
          const inverted =
            !!params.get("to") && params.get("from") > params.get("to");
          mark(inverted);
          if (!inverted) set("?" + params);
        }}
      >
        <div className="cp-grid">
          <Input
            optional
            title="Delivered from (PKT)"
            type="date"
            name="from"
          />
          <Input
            optional
            title="Delivered through (PKT)"
            name="to"
            type="date"
          />
        </div>
        {invalid && <p role="alert">End date must be on or after the start.</p>}
        <button className="btn mt-4">Apply dates</button>
      </form>
      <FinalTotals key={query} base={base} query={query} canExport={!invalid} />
    </>
  );
}

export function FinalTotals({ base, query, canExport = false }) {
  const { value: r, notice } = useData(
    (signal) => get(base + "/fleet/profit" + query, signal),
    base + query,
  );
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const dates = new URLSearchParams(query);
  async function download() {
    setBusy(true);
    setError("");
    try {
      const response = await api.get(base + "/fleet/profit.csv" + query, {
        responseType: "blob",
      });
      if (!response.data.type.startsWith("text/csv")) throw Error();
      const url = URL.createObjectURL(response.data);
      const a = document.createElement("a");
      a.href = url;
      a.download = "fleet-profit-" + base.split("/").at(-1) + ".csv";
      a.click();
      setTimeout(() => URL.revokeObjectURL(url), 30000);
    } catch (e) {
      setError(
        e.response?.status === 409
          ? "Over 10,000 trips. Choose a shorter date range."
          : "CSV unavailable. Check access and retry.",
      );
    } finally {
      setBusy(false);
    }
  }
  return (
    <section className="fl-results" aria-label="Final fleet actuals">
      <h2>
        Final actuals ·{" "}
        {query && dates.size
          ? (dates.get("from") || "Earliest") +
            " to " +
            (dates.get("to") || "Latest") +
            " (PKT)"
          : "All delivery dates (PKT)"}
      </h2>
      {notice || (
        <>
          <p role="status">
            {r.finalized_count} closed and certified trips ·{" "}
            {r.incomplete_count} other delivered trips excluded. Only approved
            expenses count.
          </p>
          <Figures report={r} />
          {canExport && (
            <button
              className="btn"
              disabled={busy || !r.finalized_count}
              onClick={download}
            >
              {busy ? "Preparing CSV…" : "Export finalized trips (CSV)"}
            </button>
          )}
          {error && <p role="alert">{error}</p>}
        </>
      )}
    </section>
  );
}
