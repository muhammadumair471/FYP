import { useRef, useState, useEffect } from "react";
import NotificationBell from "./NotificationBell";
import ProfileMenu from "./ProfileMenu";
import { Link, NavLink } from "react-router-dom";
import { ArrowRight, Menu, X } from "lucide-react";
import Brand from "./Brand";
import { useDemo } from "../hooks/useDemo";

export default function Navigation() {
  const { user, open, post } = useDemo();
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
  function show(action) {
    if (expanded) toggle.current.focus();
    setExpanded(false);
    action();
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
          <NavLink to="/loads">Find loads</NavLink>
          {(!user || user.role === "Customer") && (
            <button onClick={() => show(post)}>Post a load</button>
          )}
          <button onClick={() => show(() => open("help"))}>How it works</button>
          {user && <NavLink to="/dashboard">Workspace</NavLink>}
        </nav>
      </div>
    </header>
  );
}
