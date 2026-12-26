import { createContext, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { CalendarDays } from "lucide-react";
import { read, save, changeLoad, trucks, cities, date } from "../market";
import { Modal, Field } from "../components/Dialog";
import { money, display } from "../utils/format";
export const DemoContext = createContext(null);
export function DemoProvider({ children }) {
  const nav = useNavigate();
  const [db, setDb] = useState(read),
    [modal, open] = useState(""),
    [pending, setPending] = useState(""),
    [error, setError] = useState("");
  const user = db.profiles.find((p) => p.id === db.current);
  const load = db.loads.find((l) => l.id === modal);
  const owner = user && user.id === load?.owner;
  const offer = load?.offers.find((o) => o.id === user?.id);
  const dashboard = user?.role === "Customer" ? "My loads" : "My offers";
  useEffect(() => {
    setError("");
  }, [modal]);
  useEffect(() => {
    const refresh = () => setDb(read());
    window.addEventListener("storage", refresh);
    return () => window.removeEventListener("storage", refresh);
  }, []);
  function commit(next) {
    if (
      localStorage.getItem("dispatch-demo-v1") &&
      JSON.stringify(read()) !== JSON.stringify(db)
    ) {
      setDb(read());
      setError("The marketplace changed. Please try again.");
      return false;
    }
    try {
      save(next);
      setDb(next);
      return true;
    } catch {
      setError("Browser storage unavailable");
      return false;
    }
  }
  function close() {
    open("");
    setPending("");
  }
  function post() {
    if (!user) {
      setPending("post");
      open("register");
    } else open(user.role === "Customer" ? "post" : "account");
  }
  function login(profile, profiles = db.profiles) {
    if (!commit({ ...db, profiles, current: profile.id })) return;
    open(
      pending === "post" && profile.role !== "Customer" ? "account" : pending,
    );
    setPending("");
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
          : setError("No local profile with that email. Sign up first.");
      if (found)
        return setError("This email already has a profile. Log in instead.");
      const profile = { ...data, id: crypto.randomUUID() };
      return login(profile, [...db.profiles, profile]);
    }
    if (modal === "post") {
      if (user?.role !== "Customer")
        return setError("Please use a customer profile.");
      if (data.from.toLowerCase() === data.to.toLowerCase())
        return setError("Please choose two different cities.");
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
        setError("");
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <DemoContext.Provider value={{ db, user, post, open, dashboard }}>
      <datalist id="cities">
        {cities.map((c) => (
          <option key={c}>{c}</option>
        ))}
      </datalist>

      {children}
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
                    setPending(load.id);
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
    </DemoContext.Provider>
  );
}
