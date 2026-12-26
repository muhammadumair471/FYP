import { Link } from "react-router-dom";
import { loadProfile } from "../services/api";
import { useSession } from "../hooks/useSession";
import { all, useData, Empty, Badge } from "../customer/shared";
import { useFleet, Action, Input } from "./shared";

const flags = {
  is_owner: "Owner",
  is_dispatcher: "Dispatcher",
  is_driver: "Driver",
  can_bid: "Company bidding",
};
const roles = (m) =>
  Object.keys(flags)
    .filter((k) => m[k])
    .map((k) => flags[k])
    .join(", ");

export function CompanyForm({ company }) {
  return (
    <Action
      title={company ? "Edit company" : "Create company"}
      path={company ? "" : "/companies"}
      method={company ? "patch" : "post"}
      done={company ? undefined : loadProfile}
      payload={(f) => ({
        ...f,
        address: f.address || null,
        contact_email: f.contact_email || null,
        contact_phone: f.contact_phone || null,
        operating_areas: f.operating_areas
          .split(",")
          .map((a) => a.trim())
          .filter(Boolean),
      })}
    >
      {company && <p>Changes reset verification to pending.</p>}
      <Input
        name="name"
        title="Company name"
        value={company?.name}
        maxLength={120}
      />
      <Input
        name="contact_email"
        title="Contact email"
        type="email"
        optional
        value={company?.contact_email}
      />
      <Input
        name="contact_phone"
        title="Phone"
        type="tel"
        optional
        value={company?.contact_phone}
      />
      <Input
        name="address"
        title="Address"
        optional
        value={company?.address}
        maxLength={300}
      />
      <Input
        name="operating_areas"
        title="Operating areas, separated by commas"
        optional
        value={company?.operating_areas.join(", ")}
      />
    </Action>
  );
}
export function CompanySetup() {
  const { value, notice } = useData((signal) =>
    all("/users/me/invitations", signal),
  );
  return (
    <main className="customer fleet wrap">
      <Link to="/dashboard">← Workspace</Link>
      <div className="cp-between">
        <h1>Companies and invitations</h1>
        <CompanyForm />
      </div>
      <p>
        Creating a separate company makes you its first owner. Return to your
        workspace after saving to see updated roles.
      </p>
      {notice ||
        (!value.length ? (
          <Empty>No pending invitations</Empty>
        ) : (
          value.map((i) => (
            <div key={i.membership_id} className="cp-box cp-between">
              <div>
                <b>{i.company_name}</b>
                <p>{roles(i)}</p>
              </div>
              <Action
                title="Accept invitation"
                path={
                  "/companies/" +
                  i.company_id +
                  "/members/" +
                  i.membership_id +
                  "/accept"
                }
                payload={() => undefined}
                done={loadProfile}
                submit="Join company"
              >
                Join {i.company_name} as {roles(i)}?
              </Action>
            </div>
          ))
        ))}
    </main>
  );
}
function MemberForm({ member }) {
  return (
    <Action
      title={member ? "Edit permissions" : "Invite member"}
      path={member ? "/members/" + member.id : "/members"}
      method={member ? "patch" : "post"}
      primary={!member}
      payload={(f) => {
        const result = Object.fromEntries(
          Object.keys(flags).map((k) => [k, !!f[k]]),
        );
        if (!Object.values(result).some(Boolean))
          throw new RangeError("Select at least one permission.");
        return member ? result : { ...result, email: f.email };
      }}
    >
      {member ? (
        <p>User {member.user_id}</p>
      ) : (
        <Input title="Existing account email" type="email" name="email" />
      )}
      {Object.entries(flags).map(([k, title]) => (
        <label key={k}>
          <input type="checkbox" name={k} defaultChecked={member?.[k]} />
          {title}
        </label>
      ))}
      <p>Owners can manage permissions and access financial reports.</p>
    </Action>
  );
}
export function Team() {
  const { members, owner } = useFleet(),
    { user } = useSession();
  if (!owner) return null;
  return (
    <>
      <MemberForm />
      <div className="cp-box">
        {members.map((m) => (
          <div key={m.id} className="cp-row">
            <div>
              <b>{roles(m)}</b>
              <p>
                {m.user_id === user.id ? "You · " : ""}
                {m.user_id}
              </p>
            </div>
            <div className="cp-actions">
              <Badge state={m.status} />
              {m.status !== "revoked" && m.user_id !== user.id && (
                <MemberForm member={m} />
              )}
            </div>
          </div>
        ))}
      </div>
    </>
  );
}
