import { useState } from "react";
import { MapPinned } from "lucide-react";
import { post, useData } from "../customer/shared";
import "./road-map.css";

const point = (lat, lon) =>
  Number.isFinite(lat) &&
  Math.abs(lat) <= 90 &&
  Number.isFinite(lon) &&
  Math.abs(lon) <= 180;

function stop(load, side, publicOnly) {
  const coords =
    (publicOnly ? null : load[side + "_coordinates"]) ?? load[side + "_area"];
  if (coords != null && !point(coords.lat, coords.lon)) return null;
  const id = load[side + "_id"];
  if (id) return { location_id: id };
  return coords ? { lat: coords.lat, lon: coords.lon } : null;
}

// Local equirectangular projection. No tiles, external browser requests or inferred roads.
function project(result) {
  const line = result?.geometry;
  const points = line?.coordinates;
  if (
    result?.status !== "available" ||
    result.provider !== "osrm" ||
    !Number.isFinite(result.distance_m) ||
    result.distance_m <= 0 ||
    !Number.isFinite(result.duration_s) ||
    result.duration_s <= 0 ||
    line?.type !== "LineString" ||
    !Array.isArray(points) ||
    points.length < 2 ||
    points.length > 10000 ||
    !points.every(
      (p) => Array.isArray(p) && p.length === 2 && point(p[1], p[0]),
    )
  )
    return null;

  const xs = points.map(([lon]) => lon);
  const ys = points.map(([, lat]) => lat);
  const west = Math.min(...xs),
    east = Math.max(...xs);
  const north = Math.max(...ys),
    south = Math.min(...ys);
  const aspect = Math.cos(((north + south) * Math.PI) / 360);
  const scale = Math.min(510 / ((east - west) * aspect), 172 / (north - south));
  if (!Number.isFinite(scale) || east - west > 180) return null;
  const route = points.map(([x, y]) => [
    280 + (x - (west + east) / 2) * scale * aspect,
    110 - (y - (north + south) / 2) * scale,
  ]);
  const [x, y] = route[0],
    [endX, endY] = route.at(-1);
  return Math.hypot(endX - x, endY - y) > 1 ? route : null;
}

function Result({ request, approximate }) {
  const { value, notice, reload } = useData(async () => {
    try {
      const result = await post(
        "/routes/estimate",
        request,
        crypto.randomUUID(),
      );
      return { result, route: project(result) };
    } catch {
      return { route: null };
    }
  });
  if (notice) return notice;
  const { route, result } = value;
  if (!route)
    return (
      <p role="status">
        {result?.reason === "public_city_only"
          ? "Public routing requires supported city stops."
          : result?.reason === "rate_limited"
            ? "Please wait before retrying this route."
            : "Road map unavailable."}{" "}
        <button type="button" onClick={reload}>
          Retry route
        </button>
      </p>
    );
  const distance = (result.distance_m / 1000).toLocaleString("en-PK", {
    maximumFractionDigits: 2,
  });
  const minutes = Math.ceil(result.duration_s / 60);
  return (
    <figure>
      <figcaption>
        <strong>
          Estimated road route · {distance} km · {minutes} min
        </strong>
        <p>
          A · Pickup → B · Destination{" "}
          {result.city_level || approximate
            ? " · Approximate stops"
            : " · Road endpoints"}
        </p>
      </figcaption>
      <svg
        viewBox="0 0 560 220"
        role="img"
        aria-label="OSRM road route from pickup A to destination B, north up"
      >
        <polyline
          points={route.join(" ")}
          fill="none"
          stroke="#007055"
          strokeWidth="5"
          strokeLinejoin="round"
        />
        {[route[0], route.at(-1)].map(([x, y], i) => (
          <g key={i} transform={`translate(${x},${y})`}>
            <circle
              r="19"
              fill={i ? "#102e40" : "#007055"}
              stroke="white"
              strokeWidth="3"
            />
            <text
              textAnchor="middle"
              y="7"
              fontSize="21"
              fontWeight="700"
              fill="white"
            >
              {i ? "B" : "A"}
            </text>
          </g>
        ))}
      </svg>
      <small>
        Driving estimate · Truck restrictions unverified · OSRM ·{" "}
        <a
          href="https://www.openstreetmap.org/copyright"
          rel="noreferrer"
          target="_blank"
        >
          © OpenStreetMap contributors
        </a>
        {" · "}
        <a
          href="https://www.openstreetmap.org/fixthemap"
          target="_blank"
          rel="noreferrer"
        >
          Fix the map
        </a>
        {result.city_level && (
          <>
            {" · "}
            <a
              href="https://www.geonames.org/PK/largest-cities-in-pakistan.html"
              target="_blank"
              rel="noreferrer"
            >
              GeoNames
            </a>
          </>
        )}
      </small>
    </figure>
  );
}

function Preview({ request, approximate }) {
  const [open, setOpen] = useState(false);
  return (
    <section className="road-map" aria-label="Road estimate">
      <button type="button" aria-expanded={open} onClick={() => setOpen(!open)}>
        <MapPinned size={18} aria-hidden="true" />{" "}
        {open ? "Hide route" : "Show road route"}
      </button>
      {open && <Result request={request} approximate={approximate} />}
    </section>
  );
}

export default function RoadMap({ load, publicOnly = false }) {
  const origin = stop(load, "pickup", publicOnly);
  const destination = stop(load, "destination", publicOnly);
  if (
    !origin ||
    !destination ||
    JSON.stringify(origin) === JSON.stringify(destination)
  )
    return <p>Road map unavailable for these stops.</p>;
  const request = { origin, destination, geometry: true };
  return (
    <Preview
      key={JSON.stringify(request)}
      request={request}
      approximate={publicOnly || !!load.pickup_area || !!load.destination_area}
    />
  );
}
