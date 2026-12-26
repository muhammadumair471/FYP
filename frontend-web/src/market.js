export const trucks = [
  "Mazda",
  "Shehzore",
  "Container",
  "Flatbed",
  "Box truck",
  "Trailer",
  "Refrigerated",
];
export function date(offset = 0) {
  const d = new Date();
  d.setDate(d.getDate() + offset);
  return new Intl.DateTimeFormat("sv-SE", { timeZone: "Asia/Karachi" }).format(
    d,
  );
}
const samples = [
  ["Lahore", "Karachi", "Textiles", 8000, "Container", 125000],
  ["Islamabad", "Lahore", "Electronics", 3500, "Mazda", 48000],
  ["Faisalabad", "Multan", "Wheat", 12000, "Flatbed", 65000],
  ["Karachi", "Hyderabad", "Furniture", 1500, "Shehzore", 22000],
  ["Peshawar", "Rawalpindi", "Apples", 6000, "Box truck", 52000],
  ["Multan", "Karachi", "Mangoes", 9000, "Refrigerated", 98000],
];
export const cities = [
  ...new Set([
    ...samples.flatMap((row) => row.slice(0, 2)),
    "Quetta",
    "Sialkot",
    "Gujranwala",
    "Sukkur",
    "Bahawalpur",
  ]),
].sort();
const key = "dispatch-demo-v2";
export function read() {
  let stored;
  try {
    const candidate = JSON.parse(localStorage.getItem(key));
    if (
      Array.isArray(candidate?.loads) &&
      candidate.loads.every(
        (l) =>
          Array.isArray(l?.offers) &&
          ["id", "from", "to", "truck", "date", "goods"].every(
            (field) => typeof l[field] === "string",
          ),
      )
    )
      stored = candidate;
  } catch {
    /* Public preview still works with browser storage disabled. */
  }
  const data = stored ?? {
    loads: samples.map(([from, to, goods, kg, truck, budget], i) => ({
      id: String(i),
      from,
      to,
      goods,
      kg,
      truck,
      budget,
      date: date(i + 1),
      offers: [],
    })),
  };
  data.loads.forEach((item) => {
    if (!item.owner && !item.offers.length && item.date < date())
      item.date = date(Number(item.id) + 1);
  });
  return data;
}
export function save(data) {
  localStorage.setItem(key, JSON.stringify(data));
}
export function changeLoad(load, user, action) {
  if (load.booking) throw Error("Already booked");
  if (action.accept) {
    const offer = load.offers.find((o) => o.id === action.accept);
    if (!user || user.id !== load.owner || !offer)
      throw Error("Invalid selection");
    return { ...load, booking: offer };
  }
  if (
    user?.role !== "Transporter" ||
    load.owner === user.id ||
    !Number.isInteger(action.price) ||
    action.price <= 0 ||
    load.offers.some((o) => o.id === user.id)
  )
    throw Error("Invalid offer");
  return {
    ...load,
    offers: [
      ...load.offers,
      { id: user.id, name: user.name, price: action.price },
    ],
  };
}
