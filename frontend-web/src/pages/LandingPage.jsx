import { Plus, Truck } from "lucide-react";
import { Link } from "react-router-dom";
import { useDemo } from "../hooks/useDemo";
import LoadBoard from "./LoadBoard";
export default function LandingPage() {
  const { post } = useDemo();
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
