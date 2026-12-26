import { useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Camera, MapPin, Package, CalendarDays } from "lucide-react";
import { post, problem, root, Empty } from "./shared";

const goods = [
  "general",
  "food",
  "agriculture",
  "textiles",
  "machinery",
  "construction",
  "furniture",
  "electronics",
  "other",
];
function validate(form) {
  const fields = Object.fromEntries(new FormData(form));
  delete fields.photos;
  for (const key in fields) fields[key] = fields[key].trim();
  const { length, width, height, ...body } = fields;
  if (!body.pickup_address || !body.destination_address || !body.goods_type)
    throw Error("Enter both addresses and a description.");
  if (
    body.pickup_id === body.destination_id &&
    body.pickup_address.toLowerCase() === body.destination_address.toLowerCase()
  )
    throw Error("Choose different stops.");
  if (
    !/^\d{1,9}(\.\d{1,3})?$/.test(body.weight_kg) ||
    Number(body.weight_kg) <= 0
  )
    throw Error("Enter positive kilograms with up to three decimals.");
  if (length || width || height) {
    if (!length || !width || !height)
      throw Error("Enter all three dimensions or leave them blank.");
    body.dimensions_cm = { length: +length, width: +width, height: +height };
  }
  if (!body.budget_pkr) delete body.budget_pkr;
  else if (
    !/^\d{1,14}(\.\d{1,2})?$/.test(body.budget_pkr) ||
    Number(body.budget_pkr) <= 0
  )
    throw Error("Enter a positive PKR budget with up to two decimals.");
  body.pickup_start += "+05:00";
  body.pickup_end += "+05:00";
  const start = Date.parse(body.pickup_start),
    end = Date.parse(body.pickup_end),
    day = 86400000;
  if (!(
    start > Date.now() &&
    start <= Date.now() + 365 * day &&
    end > start &&
    end - start <= 7 * day
  ))
    throw Error(
      "Choose a future pickup within 365 days and an end time within seven days of pickup.",
    );
  return body;
}
async function checkFiles(files) {
  if (files.length > 5) throw Error("Choose up to five photos.");
  for (const file of files) {
    if (
      !["image/jpeg", "image/png"].includes(file.type) ||
      !file.size ||
      file.size > 5000000
    )
      throw Error("Use JPEG or PNG photos up to 5 MB each.");
    let bitmap;
    try {
      bitmap = await createImageBitmap(file);
    } catch {
      throw Error("A photo could not be read. Choose another image.");
    }
    const pixels = bitmap.width * bitmap.height;
    bitmap.close();
    if (pixels > 12000000)
      throw Error("Each photo must be 12 megapixels or smaller.");
  }
}
export default function CreateShipment({ catalog }) {
  const nav = useNavigate(),
    progress = useRef({}),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(""),
    [draft, setDraft] = useState(null);
  if (!catalog.cities.length || !catalog.categories.length)
    return (
      <Empty>
        Locations or vehicle categories are unavailable. Please contact the
        operator.
      </Empty>
    );
  async function submit(e) {
    e.preventDefault();
    if (busy) return;
    const form = e.currentTarget,
      job = progress.current;
    setError("");
    try {
      if (!job.id) {
        const body = validate(form);
        const files = Array.from(form.elements.photos.files);
        setBusy("Checking shipment…");
        await checkFiles(files);
        if (job.payload !== JSON.stringify(body)) {
          job.payload = JSON.stringify(body);
          job.create = crypto.randomUUID();
        }
        setBusy("Saving draft…");
        const result = await post("/loads", body, job.create);
        job.id = result.id;
        job.files = files.map((file) => ({ file, key: crypto.randomUUID() }));
        job.publish = crypto.randomUUID();
        setDraft(job.id);
      }
      const path = "/loads/" + job.id;
      while (job.files.length) {
        setBusy("Uploading photos · " + job.files.length + " left");
        const { file, key } = job.files[0],
          data = new FormData();
        data.append("file", file);
        await post(path + "/images", data, key);
        job.files.shift();
      }
      setBusy("Publishing…");
      await post(path + "/publish", undefined, job.publish);
      nav(root + path, { replace: true });
    } catch (err) {
      setError(err.isAxiosError ? problem(err) : err.message);
      setBusy("");
    }
  }
  return (
    <>
      <h1>Create shipment</h1>
      <form className="cp-form" onSubmit={submit}>
        <fieldset disabled={!!busy || !!draft}>
          <section className="cp-box">
            <h2>
              <MapPin />
              Route
            </h2>
            <p>
              Exact addresses and photos stay private. Use the city list for
              both stops.
            </p>
            <div className="cp-grid">
              {["pickup", "destination"].map((stop) => (
                <div key={stop}>
                  <label>
                    {stop === "pickup" ? "Pickup" : "Destination"} city
                    <select required name={stop + "_id"} defaultValue="">
                      <option disabled value="">
                        Select city
                      </option>
                      {catalog.cities.map((c) => (
                        <option value={c.id} key={c.id}>
                          {c.city} · {c.province}
                        </option>
                      ))}
                    </select>
                  </label>
                  <label>
                    {stop === "pickup" ? "Pickup" : "Destination"} address
                    <input required name={stop + "_address"} maxLength={300} />
                  </label>
                </div>
              ))}
            </div>
          </section>
          <section className="cp-box">
            <h2>
              <CalendarDays />
              Pickup window
            </h2>
            <p>Pakistan time (UTC+5) · Up to seven days</p>
            <div className="cp-grid">
              <label>
                Start
                <input required type="datetime-local" name="pickup_start" />
              </label>
              <label>
                End
                <input required type="datetime-local" name="pickup_end" />
              </label>
            </div>
          </section>
          <section className="cp-box">
            <h2>
              <Package />
              Freight details
            </h2>
            <div className="cp-grid">
              <label>
                Goods category
                <select required name="goods_category" defaultValue="">
                  <option disabled value="">
                    Choose category
                  </option>
                  {goods.map((k) => (
                    <option key={k} value={k}>
                      {k}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                Required vehicle
                <select required name="category_id" defaultValue="">
                  <option disabled value="">
                    Choose vehicle
                  </option>
                  {catalog.categories.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.label}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                Weight (kg)
                <input
                  required
                  name="weight_kg"
                  type="number"
                  step="0.001"
                  min="0.001"
                  max="999999999.999"
                />
              </label>
              <label>
                Budget (PKR, optional)
                <input name="budget_pkr" type="number" step="0.01" min="0.01" />
              </label>
            </div>
            <label>
              Goods description
              <textarea required name="goods_type" maxLength={500} />
            </label>
            <div className="cp-grid dims">
              {["length", "width", "height"].map((k) => (
                <label key={k}>
                  {k} (cm, optional)
                  <input
                    type="number"
                    min="0.001"
                    max="100000"
                    step="any"
                    name={k}
                  />
                </label>
              ))}
            </div>
            <label>
              Special handling (optional)
              <textarea name="notes" maxLength={1500} />
            </label>
          </section>
          <section className="cp-box">
            <h2>
              <Camera />
              Optional photos
            </h2>
            <p>Up to 5 JPEG or PNG files · 5 MB and 12 megapixels each</p>
            <label>
              Shipment photos
              <input
                type="file"
                multiple
                name="photos"
                accept="image/png,image/jpeg"
              />
            </label>
          </section>
        </fieldset>
        {error && (
          <p role="alert">
            {error}{" "}
            {draft && (
              <Link to={root + "/loads/" + draft}>Review saved draft</Link>
            )}
          </p>
        )}
        <button className="btn" disabled={!!busy}>
          {busy || (draft ? "Retry remaining steps" : "Publish shipment")}
        </button>
      </form>
    </>
  );
}
