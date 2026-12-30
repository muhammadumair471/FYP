import { useRef, useState, useEffect } from "react";
import NotificationBell from "./NotificationBell";
import ProfileMenu from "./ProfileMenu";
import { Link, NavLink, useMatch } from "react-router-dom";
import { ArrowRight, Menu, X } from "lucide-react";
import Brand from "./Brand";
import { useSession } from "../hooks/useSession";
import { Modal } from "./Dialog";

export default function Navigation() {
  const { user, grants } = useSession();
  const [help, setHelp] = useState(false);
  const carrier = useMatch("/dashboard/transporter/:scope/*");
  const shipment = "/dashboard/customer/personal/new";
  const [expanded, setExpanded] = useState(false);
  const header = useRef(null);
  const toggle = useRef(null);
  useEffect(() => {
    if (!expanded) return;
    function dismiss(event) {
      if (!header.current.contains(event.target)) setExpanded(false);
    }
    function escape(event) {
      if (event.key === "Escape") {
        setExpanded(false);
        toggle.current.focus();
      }
    }
    document.addEventListener("keydown", escape);
    document.addEventListener("pointerdown", dismiss);
    document.addEventListener("focusin", dismiss);
    return () => {
      document.removeEventListener("keydown", escape);
      document.removeEventListener("pointerdown", dismiss);
      document.removeEventListener("focusin", dismiss);
    };
  }, [expanded]);
  function showHelp() {
    if (expanded) toggle.current.focus();
    setExpanded(false);
    setHelp(true);
  }
  return (
    <header ref={header}>
      <div className="wrap between">
        <Brand />
        <div className="flex items-center gap-5 order-3">
          {user ? (
            <>
              <NotificationBell />
              <ProfileMenu />
            </>
          ) : (
            <>
              <Link className="login" to="/login">
                Log in
              </Link>
              <Link className="btn" to="/register">
                Sign up <ArrowRight />
              </Link>
            </>
          )}
          <button
            className="menu"
            ref={toggle}
            aria-label="Menu"
            aria-expanded={expanded}
            aria-controls="primary-nav"
            onClick={() => setExpanded(!expanded)}
          >
            {expanded ? <X /> : <Menu />}
          </button>
        </div>
        <nav
          id="primary-nav"
          aria-label="Main"
          className={expanded ? "show" : ""}
        >
          <NavLink to="/">Home</NavLink>
          <NavLink to={carrier ? carrier.pathnameBase + "/loads" : "/loads"}>
            Find loads
          </NavLink>
          {(!user || grants.global_roles.includes("customer")) && (
            <NavLink
              to={user ? shipment : "/register"}
              state={{ from: shipment }}
            >
              Post a load
            </NavLink>
          )}
          <button onClick={showHelp}>How it works</button>
          {user && <NavLink to="/dashboard">Workspace</NavLink>}
        </nav>
      </div>
      {help && (
        <Modal title="How it works" close={() => setHelp(false)}>
          <div className="space-y-4">
            <p>
              Customers publish shipments with a pickup window, goods and
              required vehicle category.
            </p>
            <p>
              Transporters can browse without a truck. A matching available
              vehicle is required to submit an offer.
            </p>
            <p>
              Customers compare offers, confirm one booking and follow progress.
              Payment is arranged directly.
            </p>
          </div>
        </Modal>
      )}
    </header>
  );
}
