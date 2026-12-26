import RoadMap from "../components/RoadMap";
import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Empty, Badge, pk, RouteName } from "../customer/shared";
import {
  Action,
  Input,
  Filter,
  short,
  label,
  useFleet,
  pairs,
  weightProps,
  reason,
} from "./shared";
import { Expenses, TripReport } from "./Finance";

const local = (x) =>
  x ? new Date(Date.parse(x) + 5 * 3600000).toISOString().slice(0, 16) : "";
function JobForm() {
  const { cities, categories } = useFleet(),
    places = pairs(cities, (c) => c.city);
  return (
    <Action
      title="New internal job"
      path="/jobs"
      primary
      payload={(f) => {
        if (f.pickup_id === f.destination_id)
          throw new RangeError("Choose distinct cities.");
        if (!f.revenue_pkr) delete f.revenue_pkr;
        return f;
      }}
    >
      <Input title="Pickup" name="pickup_id" choices={places} />
      <Input title="Destination" name="destination_id" choices={places} />
      <Input title="Pickup date (PKT)" name="pickup_date" type="date" />
      <Input title="Goods" name="goods_type" maxLength={200} />
      <Input
        title="Vehicle category"
        name="category_id"
        choices={pairs(
          categories.filter((c) => c.status === "active"),
          (c) => c.label,
        )}
      />
      <Input title="Weight (kg)" name="weight_kg" {...weightProps} />
      <Input
        title="Contract revenue (PKR, optional)"
        name="revenue_pkr"
        optional
        type="number"
        min="0"
        step="0.01"
      />
    </Action>
  );
}
function Plan({ job, trip }) {
  const { root } = useFleet(),
    go = useNavigate();
  return (
    <Action
      title={trip ? "Reschedule" : job ? "Plan trip" : "Plan from booking"}
      path={trip ? "/trips/" + trip.id : "/trips"}
      method={trip ? "patch" : "post"}
      done={trip ? undefined : (t) => go(root + "/trips/" + t.id)}
      payload={(f) => {
        if (f.start_at >= f.end_at)
          throw new RangeError("End time must follow start.");
        if (job && f.start_at.slice(0, 10) !== job.pickup_date)
          throw new RangeError("Start on the job pickup date.");
        if (job) f.internal_job_id = job.id;
        return {
          ...f,
          start_at: f.start_at + "+05:00",
          end_at: f.end_at + "+05:00",
        };
      }}
    >
      {job ? (
        <p>
          {job.goods_type} · {job.pickup_date}
        </p>
      ) : (
        !trip && (
          <>
            <p>
              Enter the confirmed booking ID supplied by your company carrier.
              Start inside the pickup window.
            </p>
            <Input title="Booking UUID" name="booking_id" maxLength={36} />
          </>
        )
      )}
      <Input
        title="Start (PKT)"
        type="datetime-local"
        name="start_at"
        value={local(trip?.start_at)}
      />
      <Input
        title="End (PKT)"
        type="datetime-local"
        name="end_at"
        value={local(trip?.end_at)}
      />
    </Action>
  );
}
export function Board() {
  const scope = useFleet(),
    [filter, set] = useState("");
  const jobs = scope.jobs.filter((j) => j.status === "open"),
    trips = scope.trips
      .filter((t) => !filter || t.status === filter)
      .sort((a, b) => Date.parse(a.start_at) - Date.parse(b.start_at));
  return (
    <>
      <div className="cp-between">
        <h2>Open jobs · {jobs.length}</h2>
        <div className="cp-actions">
          <Plan />
          <JobForm />
        </div>
      </div>
      {jobs.length ? (
        <div className="cp-box">
          {jobs.map((j) => (
            <div key={j.id} className="cp-row">
              <div>
                <RouteName load={j} catalog={scope} />
                <p>
                  {j.goods_type} · {j.weight_kg} kg · {j.pickup_date}
                </p>
              </div>
              <Plan job={j} />
            </div>
          ))}
        </div>
      ) : (
        <Empty>No unplanned internal jobs</Empty>
      )}
      <div className="cp-between">
        <h2>Trips · {trips.length}</h2>
        <Filter
          title="Trip status"
          values={[...new Set(scope.trips.map((t) => t.status))]}
          change={set}
        />
      </div>
      {trips.length ? (
        <div className="cp-box">
          {trips.map((t) => {
            const job = scope.jobs.find((j) => j.id === t.internal_job_id);
            const pair = scope.assignments.find(
              (a) =>
                a.trip_id === t.id &&
                !["cancelled", "released"].includes(a.status),
            );
            return (
              <Link
                key={t.id}
                className="cp-row"
                to={scope.root + "/trips/" + t.id}
              >
                <div>
                  <b>
                    {short(t.id)} · {job?.goods_type || "Marketplace booking"}
                  </b>
                  <p>
                    {pk(t.start_at)} – {pk(t.end_at)}
                  </p>
                </div>
                <div className="cp-actions">
                  <Badge state={t.status} />
                  {pair && <span>{label(pair.status)}</span>}Details →
                </div>
              </Link>
            );
          })}
        </div>
      ) : (
        <Empty>No matching trips</Empty>
      )}
    </>
  );
}
function Assign({ job }) {
  const { trip, vehicles, drivers, categories } = useFleet();
  const { start_at, end_at } = trip;
  const trucks = vehicles.filter(
    (v) =>
      v.status === "available" &&
      v.verification_status !== "rejected" &&
      (!v.available_from || v.available_from <= local(start_at).slice(0, 10)) &&
      (!v.available_until ||
        Date.parse(end_at) <= Date.parse(v.available_until + "T00:00+05:00")) &&
      (!job ||
        (v.category_id === job.category_id &&
          Number(v.capacity_kg) >= Number(job.weight_kg))),
  );
  const people = drivers.filter(
    (d) => d.status === "available" && d.license_status !== "rejected",
  );
  if (!trucks.length || !people.length)
    return (
      <p>
        No eligible {trucks.length ? "driver" : "vehicle"} available. Check
        availability, dates and registered capacity.
      </p>
    );
  return (
    <Action
      title="Assign resources"
      primary
      path={"/trips/" + trip.id + "/assignments"}
      payload={(f) => ({ ...f, start_at, end_at })}
      submit="Confirm assignment"
    >
      <p>
        {pk(start_at)} – {pk(end_at)}. The server checks booking requirements
        and calendar conflicts on save.
      </p>
      <Input
        title="Vehicle"
        name="vehicle_id"
        choices={pairs(
          trucks,
          (t) =>
            t.registration +
            " · " +
            categories.find((c) => c.id === t.category_id)?.label +
            " · " +
            t.capacity_kg +
            " kg",
        )}
      />
      <Input
        title="Driver"
        name="driver_id"
        choices={pairs(people, (d) => d.display_name + " " + short(d.id))}
      />
    </Action>
  );
}
export function Trip() {
  const {
    trip: t,
    jobs,
    assignments,
    drivers,
    vehicles,
    events,
    owner,
    root,
    ...catalog
  } = useFleet();
  const job = jobs.find((j) => j.id === t.internal_job_id);
  return (
    <>
      <Link to={root + "/trips"}>← Dispatch board</Link>
      <div className="cp-box">
        <div className="cp-between">
          <h2>Trip {short(t.id)}</h2>
          <Badge state={t.status} />
        </div>
        {job ? (
          <>
            <RouteName load={job} catalog={catalog} />
            <RoadMap load={job} />
            <p>
              {job.goods_type} · {job.weight_kg} kg ·{" "}
              {catalog.categories.find((c) => c.id === job.category_id)?.label}
            </p>
          </>
        ) : (
          <p>Booking {t.booking_id}</p>
        )}
        <p>
          {pk(t.start_at)} – {pk(t.end_at)}
        </p>
        <div className="cp-actions mt-4">
          {t.status === "planned" && (
            <>
              <Assign job={job} />
              <Plan trip={t} />
            </>
          )}
          {job &&
            ["planned", "assigned", "acknowledged", "pickup_started"].includes(
              t.status,
            ) && (
              <Action
                title="Cancel trip"
                path={"/trips/" + t.id + "/cancel"}
                submit="Confirm cancellation"
              >
                {reason}
              </Action>
            )}
        </div>
      </div>
      <h2>Assignments</h2>
      {assignments.length ? (
        <div className="cp-box">
          {assignments.map((a) => (
            <div key={a.id} className="cp-row">
              <b>
                {vehicles.find((v) => v.id === a.vehicle_id)?.registration ||
                  short(a.vehicle_id)}{" "}
                ·{" "}
                {drivers.find((d) => d.id === a.driver_id)?.display_name ||
                  short(a.driver_id)}
              </b>
              <Badge state={a.status} />
            </div>
          ))}
        </div>
      ) : (
        <Empty>Awaiting assignment</Empty>
      )}
      <h2>Activity</h2>
      {events.length ? (
        <ol className="cp-box cp-timeline">
          {events.map((e) => (
            <li key={e.id}>
              <b>{label(e.event)}</b>
              <p>
                {pk(e.occurred_at)} {e.notes}
              </p>
            </li>
          ))}
        </ol>
      ) : (
        <Empty>No milestones recorded</Empty>
      )}
      <Expenses />
      {owner && <TripReport />}
    </>
  );
}
