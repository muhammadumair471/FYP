import { Link, Navigate } from "react-router-dom";
import { useSession } from "../hooks/useSession";
import { workspaces } from "../routes/workspaces";

export default function LoadBoard({ home = false }) {
  const session = useSession();
  const carriers = session.user
    ? workspaces(session).filter((g) => g.role === "transporter" && g.carrier)
    : [];
  if (!home && carriers.length === 1)
    return <Navigate replace to={carriers[0].root + "/loads"} />;

  return (
    <main className="wrap py-10">
      <h2>Available loads</h2>
      {!session.user ? (
        <>
          <p className="my-4">
            Sign in as a transporter to see customer shipments that match your
            vehicles.
          </p>
          <Link className="btn" to="/login" state={{ from: "/loads" }}>
            Log in to find loads
          </Link>
        </>
      ) : carriers.length ? (
        <>
          <p className="my-4">
            Choose a carrier to view matching customer shipments.
          </p>
          <div className="flex flex-wrap gap-3">
            {carriers.map(({ root, company }) => (
              <Link className="btn" key={root} to={root + "/loads"}>
                {company ? "Company " + company.slice(0, 8) : "Personal loads"}
              </Link>
            ))}
          </div>
        </>
      ) : (
        <>
          <p className="my-4">
            A transporter account is required to browse shipments.
          </p>
          <Link className="green" to="/dashboard">
            Open your workspace
          </Link>
        </>
      )}
    </main>
  );
}
