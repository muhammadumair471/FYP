import React, { useState, useRef, useEffect } from "react";
import { createRoot } from "react-dom/client";
import {
  BrowserRouter,
  Link,
  useLocation,
  useNavigate,
} from "react-router-dom";
import {
  ArrowRight,
  ArrowLeftRight,
  Truck,
  MapPin,
  CircleDot,
  Search,
  Plus,
  Package,
  CalendarDays,
  Weight,
  X,
  Menu,
  ChevronDown,
  MoveRight,
  UserRound,
} from "lucide-react";
import { read, save, changeLoad, trucks, cities, date } from "./market";
import "@fontsource-variable/manrope";
import "./style.css";

const money = (n) => "PKR " + Number(n).toLocaleString("en-US");
const display = (d) =>
  new Date(d + "T12:00").toLocaleDateString("en-GB", {
    day: "numeric",
    month: "short",
    year: "numeric",
  });
function Modal({ title, close, children }) {
  const ref = useRef();
  useEffect(() => {
    ref.current.showModal();
  }, []);
  return (
    <dialog
      ref={ref}
      onCancel={close}
      onClick={(e) => {
        if (e.target === ref.current) close();
      }}
    >
      <section className="p-6">
        <div className="between mb-5">
          <h2>{title}</h2>
          <button aria-label="Close" onClick={close}>
            <X />
          </button>
        </div>
        {children}
      </section>
    </dialog>
  );
}
function Field({ label, name, type = "text", options, ...rest }) {
  return (
    <label>
      {label}
      {options ? (
        <select name={name} required {...rest}>
          {options.map((o) => (
            <option key={o}>{o}</option>
          ))}
        </select>
      ) : (
        <input
          name={name}
          type={type}
          required
          maxLength={65}
          pattern={type === "text" ? ".*\\S.*" : undefined}
          {...rest}
        />
      )}
    </label>
  );
}
function RouteSearch({ params }) {
  const nav = useNavigate();
  const [from, F] = useState(params.get("from") || ""),
    [to, T] = useState(params.get("to") || "");
  return (
    <form
      className="search"
      onSubmit={(e) => {
        e.preventDefault();
        nav("/loads?" + new URLSearchParams(new FormData(e.currentTarget)));
      }}
    >
      <label>
        <CircleDot />
        Pickup city
        <input
          list="cities"
          name="from"
          placeholder="Where from?"
          value={from}
          onChange={(e) => F(e.target.value)}
        />
      </label>
      <button
        type="button"
        aria-label="Swap cities"
        className="swap"
        onClick={() => {
          F(to);
          T(from);
        }}
      >
        <ArrowLeftRight />
      </button>
      <label>
        <MapPin />
        Destination
        <input
          name="to"
          list="cities"
          placeholder="Where to?"
          value={to}
          onChange={(e) => T(e.target.value)}
        />
      </label>
      <label>
        <Truck />
        Truck type
        <select name="truck" defaultValue={params.get("truck") || ""}>
          <option value="">All truck types</option>
          {trucks.map((t) => (
            <option key={t}>{t}</option>
          ))}
        </select>
        <ChevronDown className="down" />
      </label>
      <button className="btn">
        <Search /> Search loads
      </button>
    </form>
  );
}
function App() {
  const { pathname, search } = useLocation(),
    nav = useNavigate(),
    params = new URLSearchParams(search);
  const home = pathname === "/",
    mine = pathname === "/dashboard";
  const [db, set] = useState(read),
    [menu, M] = useState(false),
    [modal, open] = useState(""),
    [pending, P] = useState(""),
    [error, E] = useState("");
  const user = db.profiles.find((p) => p.id === db.current);
  const load = db.loads.find((l) => l.id === modal);
  const owner = user && user.id === load?.owner;
  const offer = load?.offers.find((o) => o.id === user?.id);
  const dashboard = user?.role === "Customer" ? "My loads" : "My offers";
  useEffect(() => {
    M(false);
    window.scrollTo(0, 0);
  }, [pathname, search]);
  useEffect(() => {
    E("");
  }, [modal]);
  useEffect(() => {
    const refresh = () => set(read());
    window.addEventListener("storage", refresh);
    return () => window.removeEventListener("storage", refresh);
  }, []);
  function commit(next) {
    if (
      localStorage.getItem("dispatch-demo-v1") &&
      JSON.stringify(read()) !== JSON.stringify(db)
    ) {
      set(read());
      E("The marketplace changed. Please try again.");
      return false;
    }
    try {
      save(next);
      set(next);
      return true;
    } catch {
      E("Browser storage unavailable");
      return false;
    }
  }
  function close() {
    open("");
    P("");
  }
  function post() {
    M(false);
    if (!user) {
      P("post");
      open("register");
    } else open(user.role === "Customer" ? "post" : "account");
  }
  function login(profile, profiles = db.profiles) {
    if (!commit({ ...db, profiles, current: profile.id })) return;
    open(
      pending === "post" && profile.role !== "Customer" ? "account" : pending,
    );
    P("");
  }
  function submit(e) {
    e.preventDefault();
    const data = Object.fromEntries(
      [...new FormData(e.currentTarget)].map(([k, v]) => [k, v.trim()]),
    );
    if (modal === "register" || modal === "login") {
      data.email = data.email.toLowerCase();
      const found = db.profiles.find((p) => p.email === data.email);
      if (modal === "login")
        return found
          ? login(found)
          : E("No local profile with that email. Sign up first.");
      if (found) return E("This email already has a profile. Log in instead.");
      const profile = { ...data, id: crypto.randomUUID() };
      return login(profile, [...db.profiles, profile]);
    }
    if (modal === "post") {
      if (user?.role !== "Customer") return E("Please use a customer profile.");
      if (data.from.toLowerCase() === data.to.toLowerCase())
        return E("Please choose two different cities.");
      const item = {
        ...data,
        id: crypto.randomUUID(),
        owner: user.id,
        offers: [],
      };
      if (commit({ ...db, loads: [item, ...db.loads] })) {
        close();
        nav("/dashboard");
      }
      return;
    }
    update({ price: Number(data.price) });
  }
  function update(action) {
    try {
      const changed = changeLoad(load, user, action);
      if (
        commit({
          ...db,
          loads: db.loads.map((l) => (l.id === modal ? changed : l)),
        })
      )
        E("");
    } catch (err) {
      E(err.message);
    }
  }
  const results = db.loads.filter((l) =>
    mine
      ? user && (l.owner === user.id || l.offers.some((o) => o.id === user.id))
      : !l.booking &&
        l.date >= date() &&
        ["from", "to", "truck"].every((k) =>
          l[k]
            .toLowerCase()
            .includes((params.get(k) || "").trim().toLowerCase()),
        ),
  );
  return (
    <>
      <datalist id="cities">
        {cities.map((c) => (
          <option key={c}>{c}</option>
        ))}
      </datalist>
      <header>
        <div className="wrap between">
          <Link to="/" className="brand">
            <svg viewBox="0 0 52 40" width="47">
              <path
                fill="#009968"
                d="M10 3h23c25 0 19 34-4 34H6l5-9h18c11 0 14-16 3-16H5zM4 16h23l-5 8H0z"
              />
            </svg>
            Dispatch<span>AI</span>
          </Link>
          <nav className={menu ? "show" : ""}>
            <Link className={home ? "active" : ""} to="/">
              Home
            </Link>
            <Link className={pathname === "/loads" ? "active" : ""} to="/loads">
              Find loads
            </Link>
            <button onClick={post}>Post a load</button>
            <button
              onClick={() => {
                open("help");
                M(false);
              }}
            >
              How it works
            </button>
            {user && <Link to="/dashboard">{dashboard}</Link>}
          </nav>
          <div className="flex items-center gap-5">
            {user ? (
              <button className="btn" onClick={() => open("account")}>
                <UserRound />
                {user.name.split(" ")[0].slice(0, 12)}
              </button>
            ) : (
              <>
                <button className="login" onClick={() => open("login")}>
                  Log in
                </button>
                <button className="btn" onClick={() => open("register")}>
                  Sign up <ArrowRight />
                </button>
              </>
            )}
            <button aria-label="Menu" className="menu" onClick={() => M(!menu)}>
              <Menu />
            </button>
          </div>
        </div>
      </header>
      {home && (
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
      )}
      <main className="wrap">
        {!mine && <RouteSearch key={pathname + search} params={params} />}
        <div className="between heading">
          <h2>
            {mine ? dashboard : home ? "Latest loads" : "Available loads"}
          </h2>
          {home ? (
            <Link to="/loads">
              View all loads <ArrowRight />
            </Link>
          ) : mine && user?.role === "Customer" ? (
            <button onClick={post}>+ Post a load</button>
          ) : (
            <Link to="/loads">{search ? "Clear filters" : "All loads"}</Link>
          )}
        </div>
        <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-5">
          {results.slice(0, home ? 3 : undefined).map((l) => (
            <button className="card" key={l.id} onClick={() => open(l.id)}>
              <div className="between">
                <small>
                  <Truck />
                  {l.truck}
                </small>
                <span>
                  {l.booking
                    ? "Booked"
                    : l.date < date()
                      ? "Expired"
                      : mine && l.owner === user.id
                        ? l.offers.length + " offers"
                        : display(l.date)}
                </span>
              </div>
              <strong>
                {l.from}
                <MoveRight />
                {l.to}
              </strong>
              <div className="flex items-center gap-2">
                <Package />
                {l.goods} <b>·</b>
                <Weight />
                {Number(l.kg).toLocaleString("en-US")} kg
              </div>
              <div className="between foot">
                {money(l.booking?.price || l.budget)}
                <span>
                  View details <ArrowRight />
                </span>
              </div>
            </button>
          ))}
        </div>
        {!results.length && (
          <p className="py-10">
            {mine ? "No activity yet." : "No open loads match this route."}{" "}
            <Link className="green" to="/loads">
              Browse all loads
            </Link>
          </p>
        )}
        <footer>Dispatch AI · Local demo with sample freight listings</footer>
      </main>
      {modal && (
        <Modal
          title={
            load
              ? "Load details"
              : {
                  help: "How it works",
                  post: "Post a load",
                  login: "Log in",
                  register: "Create your account",
                  account: "Your profile",
                }[modal]
          }
          close={close}
        >
          {error && (
            <p role="alert" className="text-red-700 mb-3">
              {error}
            </p>
          )}
          {modal === "help" && (
            <div className="space-y-4">
              <p>
                <b>1. Post a load</b>
                <br />
                Choose Customer when signing up. Enter your route, cargo, pickup
                date and budget.
              </p>
              <p>
                <b>2. Make an offer</b>
                <br />
                Log out and create a Transporter profile in this browser. Find
                the load and quote a price.
              </p>
              <p>
                <b>3. Confirm a booking</b>
                <br />
                Log back in as the customer. Open My loads and accept one offer.
              </p>
            </div>
          )}
          {modal === "account" && user && (
            <div className="space-y-4">
              <p>
                {user.name} · {user.role}
              </p>
              <p>{user.email}</p>
              {user.role === "Transporter" && (
                <p>To post freight, log in as a customer.</p>
              )}
              <button
                className="btn"
                onClick={() => {
                  close();
                  nav("/dashboard");
                }}
              >
                {dashboard}
              </button>
              <button
                className="ml-6"
                onClick={() => {
                  if (commit({ ...db, current: null })) {
                    close();
                    nav("/");
                  }
                }}
              >
                Log out
              </button>
            </div>
          )}
          {["login", "register"].includes(modal) && (
            <form onSubmit={submit}>
              <p>
                Local demo only. Use a fictional email. Profiles are accessible
                by email without a password on this browser.
              </p>
              {modal === "register" && (
                <>
                  <Field label="Full name" name="name" />
                  <Field
                    label="Role"
                    name="role"
                    options={["Customer", "Transporter"]}
                    defaultValue={
                      pending && pending !== "post" ? "Transporter" : "Customer"
                    }
                  />
                </>
              )}
              <Field label="Email" name="email" type="email" />
              <button className="btn">
                {modal === "login" ? "Log in" : "Sign up"}
              </button>
              <button
                type="button"
                className="green"
                onClick={() => open(modal === "login" ? "register" : "login")}
              >
                {modal === "login"
                  ? "Create a profile"
                  : "Already registered? Log in"}
              </button>
            </form>
          )}
          {modal === "post" && (
            <form onSubmit={submit}>
              <div className="grid grid-cols-2 gap-4">
                <Field label="Pickup city" name="from" list="cities" />
                <Field label="Destination" name="to" list="cities" />
                <Field label="Goods type" name="goods" />
                <Field
                  label="Weight (kg)"
                  name="kg"
                  type="number"
                  min="1"
                  max="100000"
                />
                <Field label="Truck type" name="truck" options={trucks} />
                <Field
                  label="Pickup date"
                  type="date"
                  min={date()}
                  name="date"
                />
              </div>
              <Field
                label="Budget (PKR)"
                name="budget"
                type="number"
                min="1"
                max="999999999"
              />
              <button className="btn">Publish load</button>
            </form>
          )}
          {load && (
            <div className="space-y-4">
              <h3>
                {load.from} → {load.to}
              </h3>
              <p>
                {load.goods} · {load.kg} kg · {load.truck}
              </p>
              <p className="flex gap-2">
                <CalendarDays />
                {display(load.date)}
              </p>
              <p>Budget · {money(load.budget)}</p>
              {load.booking ? (
                <p className="green">
                  {owner || load.booking.id === user?.id
                    ? "Booking confirmed · " +
                      load.booking.name +
                      " · " +
                      money(load.booking.price)
                    : "Another offer was selected."}
                </p>
              ) : load.date < date() ? (
                <p>Pickup date has passed.</p>
              ) : owner ? (
                <>
                  <b>Offers ({load.offers.length})</b>
                  {load.offers.map((o) => (
                    <div className="between" key={o.id}>
                      {o.name} · {money(o.price)}
                      <button
                        className="btn"
                        onClick={() => update({ accept: o.id })}
                      >
                        Accept
                      </button>
                    </div>
                  ))}
                </>
              ) : offer ? (
                <p className="green">Offer submitted · {money(offer.price)}</p>
              ) : user?.role === "Transporter" ? (
                <form onSubmit={submit}>
                  <Field
                    label="Your offer (PKR)"
                    name="price"
                    type="number"
                    min="1"
                    max="999999999"
                  />
                  <button className="btn">Submit offer</button>
                </form>
              ) : user ? (
                <p>Only transporters can make offers.</p>
              ) : (
                <button
                  className="btn"
                  onClick={() => {
                    P(load.id);
                    open("login");
                  }}
                >
                  Log in to make an offer
                </button>
              )}
            </div>
          )}
        </Modal>
      )}
    </>
  );
}
createRoot(document.getElementById("root")).render(
  <BrowserRouter>
    <App />
  </BrowserRouter>,
);
