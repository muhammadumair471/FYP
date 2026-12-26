import { useEffect, useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { ChevronDown, LogOut, UserRound, LayoutDashboard } from "lucide-react";
import { useSession } from "../hooks/useSession";
import { signOut } from "../services/api";

export default function ProfileMenu() {
  const { user } = useSession(),
    [open, setOpen] = useState(false),
    root = useRef(),
    trigger = useRef(),
    navigate = useNavigate();
  useEffect(() => {
    if (!open) return;
    function dismiss(e) {
      if (!root.current.contains(e.target)) setOpen(false);
    }
    function escape(e) {
      if (e.key === "Escape") {
        setOpen(false);
        trigger.current.focus();
      }
    }
    document.addEventListener("pointerdown", dismiss);
    document.addEventListener("focusin", dismiss);
    document.addEventListener("keydown", escape);
    return () => {
      document.removeEventListener("pointerdown", dismiss);
      document.removeEventListener("focusin", dismiss);
      document.removeEventListener("keydown", escape);
    };
  }, [open]);
  return (
    <div className="profile-menu" ref={root}>
      <button
        ref={trigger}
        className="profile-toggle"
        aria-expanded={open}
        aria-label={"Profile menu for " + user.full_name}
        onClick={() => setOpen(!open)}
      >
        <span>{user.full_name[0].toUpperCase()}</span>
        <b>{user.full_name.split(" ")[0]}</b>
        <ChevronDown />
      </button>
      {open && (
        <div className="profile-links">
          <b>{user.full_name}</b>
          <p>{user.email}</p>
          <Link to="/dashboard">
            <LayoutDashboard />
            Workspace
          </Link>
          <Link to="/profile">
            <UserRound />
            My profile
          </Link>
          <button
            onClick={async () => {
              await signOut();
              navigate("/login", { replace: true });
            }}
          >
            <LogOut />
            Log out
          </button>
        </div>
      )}
    </div>
  );
}
