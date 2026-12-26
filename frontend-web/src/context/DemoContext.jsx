import { createContext, useEffect, useState } from "react";
import { useSession } from "../hooks/useSession";
import { useLocation, useNavigate } from "react-router-dom";
import { CalendarDays } from "lucide-react";
import { read, save, changeLoad, trucks, cities, date } from "../market";
import { Modal, Field } from "../components/Dialog";
import { money, display } from "../utils/format";
export const DemoContext = createContext(null);
export function DemoProvider({ children }) {
  const nav = useNavigate();
  const location = useLocation();
  const [db, setDb] = useState(read),
    [modal, open] = useState(""),
    [error, setError] = useState("");
  const { user: account, grants } = useSession();
  const role = grants?.global_roles.includes("customer")
    ? "Customer"
    : "Transporter";
  const user = account
    ? { id: account.id, role, name: "Demo transporter" }
    : null;
  const canOffer = grants?.global_roles.includes("transporter");
  const canPost = grants?.global_roles.includes("customer");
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
    try {
      if (
        localStorage.getItem("dispatch-demo-v2") &&
        JSON.stringify(read()) !== JSON.stringify(db)
      ) {
        setDb(read());
        setError("The marketplace changed. Please try again.");
        return false;
      }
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
  }
  function post() {
    if (!user)
      nav("/register", { state: { from: "/dashboard/customer/personal/new" } });
    else if (canPost) nav("/dashboard/customer/personal/new");
    else open("customerOnly");
  }
  useEffect(() => {
    if (!account) {
      open("");
      return;
    }
    if (location.state?.demo) {
      const intent = location.state.demo;
      open(intent === "post" && !canPost ? "customerOnly" : intent);
      nav(location.pathname, { replace: true, state: null });
    }
  }, [account, location.state, canPost, nav, location.pathname]);
  function submit(e) {
    e.preventDefault();
    const data = Object.fromEntries(
      [...new FormData(e.currentTarget)].map(([k, v]) => [k, v.trim()]),
    );
    if (modal === "post") {
      if (!canPost) return setError("Please use a customer profile.");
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
        nav("/demo/activity");
      }
      return;
    }
    update({ price: Number(data.price) });
  }
  function update(action) {
    try {
      const changed = changeLoad(
        load,
        canOffer ? { ...user, role: "Transporter" } : user,
        action,
      );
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
                  customerOnly: "Customer role required",
                  help: "How it works",
                  post: "Post a load",
                }[modal]
          }
          close={close}
        >
          {modal !== "help" && (
            <p className="demo-note">
              Local demo. Use fictional details only. Changes stay in this
              browser.
            </p>
          )}
          {error && (
            <p role="alert" className="text-red-700 mb-3">
              {error}
            </p>
          )}
          {modal === "customerOnly" && (
            <p>Log in with a customer role to post a demo load.</p>
          )}
          {modal === "help" && (
            <div className="space-y-4">
              <p>
                <b>1. Post a load</b>
                <br />
                Use a customer account to publish a shipment. Add your stops,
                pickup window, goods and vehicle needs.
              </p>
              <p>
                <b>2. Compare offers</b>
                <br />
                Open My loads in the customer dashboard to review carrier names,
                verification, prices and estimated times.
              </p>
              <p>
                <b>3. Confirm and track</b>
                <br />
                Accept one offer and follow Trip status in Bookings. Arrange
                payment directly with your transporter.
              </p>
              <p>
                The sample listings under Find loads and Demo activity stay in
                your browser.
              </p>
            </div>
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
              ) : canOffer ? (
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
                    nav("/login", { state: { demo: load.id } });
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
