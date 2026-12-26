import {
  Navigate,
  Route,
  Routes,
  Outlet,
  useLocation,
  useParams,
} from "react-router-dom";
import { useSession } from "../hooks/useSession";
import { loadProfile, signOut } from "../services/api";
import SiteLayout from "../layouts/SiteLayout";
import LandingPage from "../pages/LandingPage";
import LoadBoard from "../pages/LoadBoard";
import AuthPage from "../pages/AuthPage";
import Portal from "../customer/Portal";
import Fleet from "../fleet/Fleet";
import { CompanySetup } from "../fleet/Team";
import Transporter from "../transporter/Portal";
import Workspace from "../layouts/Workspace";
import "../shell.css";

function RoleWorkspace() {
  const { role, "*": view } = useParams();
  if (["owner", "dispatcher"].includes(role)) return <Fleet />;
  return role === "transporter" && view !== "vehicles" ? (
    <Transporter />
  ) : (
    <Workspace />
  );
}
function Protected() {
  const { user } = useSession();
  const location = useLocation();
  return user ? (
    <Outlet />
  ) : (
    <Navigate replace to="/login" state={{ from: location.pathname }} />
  );
}
export default function AppRoutes() {
  const { state } = useSession();
  if (state === "loading" || state === "error")
    return (
      <main className="session-state">
        {state === "loading" ? (
          <p role="status">Opening Dispatch AI…</p>
        ) : (
          <>
            <p role="alert">We couldn’t load your profile.</p>
            <button className="btn" onClick={loadProfile}>
              Retry
            </button>
            <button onClick={signOut}>Log out</button>
          </>
        )}
      </main>
    );
  return (
    <Routes>
      <Route path="/login" element={<AuthPage key="login" />} />
      <Route path="/register" element={<AuthPage key="register" signup />} />
      <Route element={<SiteLayout />}>
        <Route index element={<LandingPage />} />
        <Route path="loads" element={<LoadBoard />} />
        <Route element={<Protected />}>
          <Route path="demo/activity" element={<LoadBoard mine />} />
          <Route path="dashboard/customer/personal/*" element={<Portal />} />
          <Route path="dashboard/companies" element={<CompanySetup />} />
          <Route path="dashboard" element={<Workspace />} />
          <Route path="dashboard/:role/:scope/*" element={<RoleWorkspace />} />
          <Route path="profile" element={<Workspace profile />} />
        </Route>
        <Route path="*" element={<Navigate replace to="/" />} />
      </Route>
    </Routes>
  );
}
