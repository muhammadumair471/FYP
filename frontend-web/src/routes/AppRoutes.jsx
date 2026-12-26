import { Navigate, Route, Routes } from "react-router-dom";
import { useDemo } from "../hooks/useDemo";
import SiteLayout from "../layouts/SiteLayout";
import LandingPage from "../pages/LandingPage";
import LoadBoard from "../pages/LoadBoard";
export default function AppRoutes() {
  const { user } = useDemo();
  return (
    <Routes>
      <Route element={<SiteLayout />}>
        <Route index element={<LandingPage />} />
        <Route path="loads" element={<LoadBoard />} />
        <Route
          path="dashboard"
          element={user ? <LoadBoard mine /> : <Navigate replace to="/" />}
        />
        <Route path="*" element={<Navigate replace to="/" />} />
      </Route>
    </Routes>
  );
}
