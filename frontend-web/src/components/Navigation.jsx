import { useRef, useState, useEffect } from "react";
import { NavLink } from "react-router-dom";
import { ArrowRight, Menu, UserRound, X } from "lucide-react";
import Brand from "./Brand";
import { useDemo } from "../hooks/useDemo";

export default function Navigation() {
  const { user, open, post, dashboard } = useDemo();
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
            <button className="btn" onClick={() => show(() => open("account"))}>
              <UserRound />
              {user.name.split(" ")[0].slice(0, 12)}
            </button>
          ) : (
            <>
              <button
                className="login"
                onClick={() => show(() => open("login"))}
              >
                Log in
              </button>
              <button
                className="btn"
                onClick={() => show(() => open("register"))}
              >
                Sign up <ArrowRight />
              </button>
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
          <button onClick={() => show(post)}>Post a load</button>
          <button onClick={() => show(() => open("help"))}>How it works</button>
          {user && <NavLink to="/dashboard">{dashboard}</NavLink>}
        </nav>
      </div>
    </header>
  );
}
