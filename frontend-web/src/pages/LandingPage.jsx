import { Plus, Truck } from "lucide-react";
import { Link, useNavigate } from "react-router-dom";
import { useSession } from "../hooks/useSession";
import LoadBoard from "./LoadBoard";
export default function LandingPage() {
  const { user, grants } = useSession();
  const navigate = useNavigate();
  function post() {
    const from = "/dashboard/customer/personal/new";
    if (!user) navigate("/register", { state: { from } });
    else
      navigate(grants.global_roles.includes("customer") ? from : "/dashboard");
  }
  return (
    <>
      <section className="hero">
        <div className="wrap">
          <div className="tag">
            <i /> Pakistan’s freight marketplace
          </div>
          <h1>
            Move freight
            <br />
            across <span>Pakistan.</span>
          </h1>
          <p>
            Connect with transporters, compare offers, and find
            <br className="desktop" /> the right load for your truck.
          </p>
          <div className="flex gap-4">
            <button className="btn" onClick={post}>
              <Plus /> Post a load
            </button>
            <Link className="btn outlineBtn" to="/loads">
              <Truck /> Find loads
            </Link>
          </div>
        </div>
      </section>
      <LoadBoard home />
    </>
  );
}
