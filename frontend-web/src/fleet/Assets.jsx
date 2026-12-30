import { useId, useState } from "react";
import { Badge, Empty } from "../customer/shared";
import {
  useFleet,
  Action,
  Filter,
  Input,
  options,
  pairs,
  weightProps,
} from "./shared";

function AssetForm({ vehicle, row, states }) {
  const { categories, cities, members, drivers, personal } = useFleet();
  const bodyList = useId();
  const candidates =
    vehicle || row
      ? []
      : members.filter(
          (m) =>
            m.is_driver &&
            m.status === "active" &&
            !drivers.some((d) => d.user_id === m.user_id),
        );
  if (!vehicle && !row && !candidates.length)
    return (
      <p>
        No unregistered driver accounts. Invite a driver from Team members and
        wait for acceptance.
      </p>
    );
  return (
    <Action
      title={(row ? "Edit " : "Add ") + (vehicle ? "vehicle" : "driver")}
      primary={!row}
      path={(vehicle ? "/vehicles" : "/drivers") + (row ? "/" + row.id : "")}
      method={row ? "patch" : "post"}
      payload={(f) => {
        if (vehicle && f.available_until <= f.available_from)
          throw new RangeError("End date must follow the first available day.");
        if (vehicle) {
          f.body_type = f.body_type.trim();
          for (const key of ["body_type", "cargo_length_ft"]) {
            if (f[key]) continue;
            if ((personal && !row) || row?.[key])
              throw new RangeError(
                "Enter the truck body type and usable cargo length.",
              );
            delete f[key];
          }
        }
        if (!vehicle && !f.license_number) delete f.license_number;
        if (row)
          for (const k of Object.keys(f)) if (f[k] === row[k]) delete f[k];
        if (!Object.keys(f).length)
          throw new RangeError("Change a field before saving.");
        return f;
      }}
    >
      {vehicle ? (
        <>
          <Input
            title="Registration"
            name="registration"
            maxLength={40}
            value={row?.registration}
          />
          <Input
            title="Category"
            name="category_id"
            choices={pairs(
              categories.filter(
                (c) => c.status === "active" || c.id === row?.category_id,
              ),
              (c) => c.label,
            )}
            value={row?.category_id}
          />
          <Input
            title="Truck body type"
            name="body_type"
            list={bodyList}
            placeholder="Choose or enter a type"
            maxLength={60}
            optional={row ? !row.body_type : !personal}
            value={row?.body_type}
          />
          <datalist id={bodyList}>
            {[
              "Box truck",
              "Flatbed",
              "Open body",
              "Container",
              "Refrigerated truck",
              "Tanker",
              "Tipper",
            ].map((type) => (
              <option key={type} value={type} />
            ))}
          </datalist>
          <Input
            title="Usable cargo length (ft)"
            name="cargo_length_ft"
            type="number"
            min="0.01"
            max="999.99"
            step="0.01"
            placeholder="e.g. 40"
            optional={row ? !row.cargo_length_ft : !personal}
            value={row?.cargo_length_ft}
          />
          <Input
            title="Registered capacity (kg) · maximum payload"
            name="capacity_kg"
            {...weightProps}
            value={row?.capacity_kg}
          />
          <Input
            title="Current city"
            name="city_id"
            choices={pairs(cities, (c) => c.city)}
            value={row?.city_id}
          />
          <Input
            title="Available from"
            name="available_from"
            type="date"
            value={row?.available_from}
          />
          <Input
            title="Available until (exclusive)"
            name="available_until"
            type="date"
            value={row?.available_until}
          />
        </>
      ) : (
        <>
          {row ? (
            <b>{row.display_name}</b>
          ) : (
            <Input
              title="Active driver account"
              name="user_id"
              choices={candidates.map((m) => [m.user_id, m.user_id])}
            />
          )}

          <Input
            title={row ? "New licence number (optional)" : "Licence number"}
            name="license_number"
            optional={!!row}
            maxLength={40}
            autoComplete="off"
          />
        </>
      )}
      <Input
        title="Availability status"
        name="status"
        choices={options(states)}
        value={row?.status || "available"}
      />
    </Action>
  );
}
export default function Assets({ page }) {
  const scope = useFleet(),
    [filter, set] = useState("");
  const vehicle = page === "vehicles",
    states = vehicle
      ? scope.personal
        ? ["available", "unavailable"]
        : ["available", "maintenance", "unavailable"]
      : ["available", "off_duty", "suspended"];
  const canEdit = scope.owner || (vehicle && scope.personal);
  const rows = scope[page].filter((r) => !filter || r.status === filter);
  const form = (row) => (
    <AssetForm row={row} vehicle={vehicle} states={states} />
  );
  return (
    <>
      <div className="cp-between">
        <Filter values={states} change={set} />
        {canEdit && form()}
      </div>
      {!rows.length ? (
        <Empty>No matching {page}</Empty>
      ) : (
        <div className="cp-box">
          {rows.map((r) => (
            <div className="cp-row" key={r.id}>
              <div>
                <b>{vehicle ? r.registration : r.display_name}</b>
                {vehicle ? (
                  <>
                    <p>
                      {
                        scope.categories.find((c) => c.id === r.category_id)
                          ?.label
                      }{" "}
                      {r.body_type && " · " + r.body_type}
                      {r.cargo_length_ft &&
                        " · " + Number(r.cargo_length_ft) + " ft"}
                      {" · "}
                      {r.capacity_kg} kg max payload ·{" "}
                      {scope.cities.find((c) => c.id === r.city_id)?.city}
                    </p>
                    <p>
                      {r.available_from} to {r.available_until} (exclusive) ·
                      Verification {r.verification_status}
                    </p>
                  </>
                ) : (
                  <p>
                    Licence {r.license_status}
                    {scope.owner && " · " + (r.email || r.user_id)}
                  </p>
                )}
              </div>
              <div className="cp-actions">
                <Badge state={r.status} />
                {canEdit && form(r)}
              </div>
            </div>
          ))}
        </div>
      )}
    </>
  );
}
