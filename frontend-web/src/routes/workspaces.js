import {
  Package,
  Truck,
  Building2,
  Route,
  SteeringWheel,
  ShieldCheck,
} from "lucide-react";

const groups = {
  customer: [
    "Customer",
    Package,
    [
      ["Customer dashboard", "/overview"],
      ["Create shipment", "/new"],
      ["My loads", "/users/me/loads"],
      ["Bookings", "/bookings"],
    ],
  ],
  transporter: [
    "Transporter",
    Truck,
    [
      ["Transporter dashboard", "/overview"],
      ["Available loads", "/loads"],
      ["My offers", "/offers"],
      ["Active bookings", "/bookings"],
      ["My vehicles", "/users/me/vehicles"],
    ],
  ],
  owner: [
    "Fleet owner",
    Building2,
    [
      ["Vehicles", "/vehicles"],
      ["Drivers", "/drivers"],
      ["Trips", "/trips"],
      ["Expenses", "/expenses"],
      ["Fleet profit", "/fleet/profit"],
    ],
  ],
  dispatcher: [
    "Dispatcher",
    Route,
    [
      ["Dispatch trips", "/trips"],
      ["Assignments", "/assignments"],
      ["Internal jobs", "/jobs"],
    ],
  ],
  driver: ["Driver", SteeringWheel, [["My assignments", "/my-assignments"]]],
  admin: ["Admin", ShieldCheck, [["Admin access", "/users/me/roles"]]],
};
export function workspaces({ user, grants }) {
  const result = [];
  function add(role, company, carrier) {
    if (!Object.hasOwn(groups, role)) return;
    const [label, Icon, links] = groups[role];
    const scope = company || "personal";
    const root = "/dashboard/" + role + "/" + scope;
    const items = links
      .filter(
        ([, path]) =>
          !company || role !== "transporter" || path !== "/users/me/vehicles",
      )
      .map(([name, path]) => ({
        name,
        href: root + "/" + path.split("/").at(-1),
        url:
          company && role !== "transporter"
            ? "/companies/" + company + path
            : path,
        headers:
          carrier && path !== "/users/me/vehicles"
            ? { "X-Carrier-Id": carrier }
            : {},
      }));
    result.push({ root, role, company, carrier, label, Icon, items });
  }
  for (const role of grants.global_roles)
    add(role, null, role === "transporter" ? user.personal_carrier_id : null);
  for (const membership of grants.memberships) {
    for (const role of membership.roles) add(role, membership.company_id);
    if (
      membership.can_bid &&
      membership.carrier_id &&
      grants.global_roles.includes("transporter")
    )
      add("transporter", membership.company_id, membership.carrier_id);
  }
  return result;
}
