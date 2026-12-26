import { useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  ArrowLeftRight,
  Truck,
  MapPin,
  CircleDot,
  Search,
  ChevronDown,
} from "lucide-react";
import { trucks } from "../market";
export default function RouteSearch({ params }) {
  const nav = useNavigate();
  const [from, setFrom] = useState(params.get("from") || ""),
    [to, setTo] = useState(params.get("to") || "");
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
          onChange={(e) => setFrom(e.target.value)}
        />
      </label>
      <button
        type="button"
        aria-label="Swap cities"
        className="swap"
        onClick={() => {
          setFrom(to);
          setTo(from);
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
          onChange={(e) => setTo(e.target.value)}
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
