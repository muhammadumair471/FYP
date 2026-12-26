import React, { useState, useMemo, useEffect } from "react";
import { View, Text, ActivityIndicator, Alert } from "react-native";
import { randomUUID } from "expo-crypto";
import { writer } from "./api.mjs";
import { Button, Choice, Page, ErrorText, s, useTask } from "./ui";
import Filters from "./Filters";
import { activeBookings, readScreen, acceptOffer } from "./market.mjs";
import Vehicles from "./Vehicles";
import { Form } from "./Forms";

const time = (x) =>
  x
    ? new Date(Date.parse(x) + 18000000)
        .toISOString()
        .slice(0, 16)
        .replace("T", " ") + " PKT"
    : "Unspecified";
const title = (x) => x.replaceAll("_", " ");
const seeded = [
  "f7fcfa5c-8da3-504c-b42a-0efe51104244",
  "14d38b4d-f77f-575f-bddf-e8e14299bdd5",
];
function Shipment({ catalog, load, id }) {
  const city = (k) =>
    catalog.cities.find((c) => c.id === load[k + "_id"])?.city || "Map area";
  return (
    <>
      <Text style={s.heading}>
        {city("pickup")} → {city("destination")}
      </Text>
      {seeded.includes(id) && (
        <Text style={s.tag}>Demo · fictional shipment and rates</Text>
      )}
      <Text style={s.sub}>
        {load.goods_category} · {load.weight_kg ?? "Unknown"} kg ·{" "}
        {catalog.categories.find((c) => c.id === load.category_id)?.label ||
          "Vehicle unspecified"}
      </Text>
      <Text style={s.sub}>
        Pickup {time(load.pickup_start)}
        {"\n"}Until {time(load.pickup_end)}
      </Text>
    </>
  );
}
function Offers({ items, customer, api, go }) {
  const [order, sort] = useState("price");
  const display = customer
    ? [...items].sort((a, b) => {
        const rank =
          Number(b.status === "submitted") - Number(a.status === "submitted");
        if (rank) return rank;
        if (order === "price") return Number(a.price_pkr) - Number(b.price_pkr);
        const stamp = (r) => (r[order] ? Date.parse(r[order]) : Infinity);
        return stamp(a) - stamp(b);
      })
    : items;
  const { busy, error, run } = useTask(),
    send = useMemo(() => writer(api.request, randomUUID), [api]);
  function accept(r) {
    Alert.alert(
      "Accept PKR " + r.price_pkr + "?",
      "This creates a booking with " +
        r.carrier_name +
        ". Arrange payment directly.",
      [
        { text: "Cancel", style: "cancel" },
        {
          text: "Accept",
          onPress: () =>
            run(async () => {
              const booking = await acceptOffer(send, r);
              go("booking", booking);
            }),
        },
      ],
    );
  }
  return (
    <>
      <ErrorText value={error} />
      {!items.length && <Text style={s.sub}>No offers yet.</Text>}
      {customer && items.length > 1 && (
        <Choice
          title="Compare active offers first"
          value={order}
          onChange={sort}
          options={[
            ["price", "Lowest price"],
            ["estimated_pickup", "Earliest pickup"],
            ["estimated_delivery", "Earliest delivery"],
          ]}
        />
      )}
      {display.map((r) => (
        <View key={r.id} style={s.card}>
          <Text style={s.tag}>
            {title(r.status)} · Load #{r.load_id.slice(0, 8)}
          </Text>
          {seeded.includes(r.load_id) && (
            <Text style={s.tag}>Demo · fictional rates</Text>
          )}
          <Text style={s.heading}>PKR {r.price_pkr}</Text>
          {customer && (
            <Text style={s.sub}>
              {r.carrier_name} ·{" "}
              {r.verification_status || "Verification unavailable"}
            </Text>
          )}
          <Text style={s.sub}>
            Pickup {time(r.estimated_pickup)}
            {"\n"}Delivery {time(r.estimated_delivery)}
          </Text>
          {r.message && <Text style={s.sub}>{r.message}</Text>}
          {customer && r.status === "submitted" && (
            <Button
              label={
                "Accept " + r.carrier_name + " offer for PKR " + r.price_pkr
              }
              disabled={busy}
              onPress={() => accept(r)}
            >
              Accept offer
            </Button>
          )}
        </View>
      ))}
    </>
  );
}
export function Screens(props) {
  const { api, carrier, go, catalog, name } = props;
  const [active, setActive] = useState(true);
  const [version, bump] = useState(0),
    [result, set] = useState({});
  useEffect(() => {
    const ctrl = new AbortController();
    set({});
    readScreen(props, ctrl.signal)
      .then((data) => {
        if (!ctrl.signal.aborted) set({ data });
      })
      .catch((e) => {
        if (!ctrl.signal.aborted) set({ error: e.message });
      });
    return () => ctrl.abort();
  }, [version, props.filters]);
  const { data, error } = result;
  const rows =
    carrier && active && name === "bookings"
      ? activeBookings(data?.items || [])
      : data?.items;
  const heading = {
    vehicles: "My vehicles",
    loads: carrier ? "Available loads" : "My loads",
    offers: "My offers",
    booking: "Booking details",
    bookings: carrier && active ? "Active bookings" : "Bookings",
    load: "Shipment",
    trip: "Trip status",
    post: "New load",
  }[name];
  return (
    <Page>
      <View style={s.row}>
        <Text style={s.title}>{heading}</Text>
        {name !== "post" && (
          <Button quiet onPress={() => bump((n) => n + 1)}>
            Refresh
          </Button>
        )}
      </View>
      {carrier && name === "loads" && (
        <Filters catalog={catalog} value={props.filters} apply={props.apply} />
      )}
      {carrier && name === "bookings" && (
        <Button quiet onPress={() => setActive(!active)}>
          {active ? "Include delivered and cancelled" : "Show active only"}
        </Button>
      )}
      {error ? (
        <ErrorText value={error} />
      ) : !data ? (
        <ActivityIndicator accessibilityLabel="Loading records" />
      ) : name === "vehicles" ? (
        <Vehicles
          {...props}
          rows={data.items}
          refresh={() => bump((x) => x + 1)}
        />
      ) : name === "post" ? (
        <Form {...props} />
      ) : name === "offers" ? (
        <Offers items={data.items} api={api} />
      ) : name === "load" ? (
        <>
          <View style={s.card}>
            <Text style={s.tag}>
              {data.load.status} · #{data.load.id.slice(0, 8)}
            </Text>
            <Shipment catalog={catalog} load={data.load} id={data.load.id} />
            {data.load.dimensions_cm && (
              <Text style={s.sub}>
                Dimensions (cm):{" "}
                {["length", "width", "height"]
                  .map((k) => data.load.dimensions_cm[k])
                  .join(" x ")}
              </Text>
            )}
            {!carrier && (
              <>
                <Text style={s.sub}>
                  {data.load.pickup_address} to {data.load.destination_address}
                </Text>
                <Text style={s.sub}>
                  {data.load.goods_type} {data.load.notes}
                </Text>
                <Text style={s.tag}>Private photos: {data.photos.length}</Text>
              </>
            )}
            {carrier &&
              ["pickup", "destination"].map((k) => {
                const area = data.load[k + "_area"];
                return area ? (
                  <Text key={k} style={s.sub}>
                    Approximate {k}: {area.lat}, {area.lon}
                  </Text>
                ) : null;
              })}
          </View>
          {carrier ? (
            data.offers.length ? (
              <Text style={s.sub}>
                You have an active offer. Check Offers for updates.
              </Text>
            ) : (
              <Form {...props} load={data.load} />
            )
          ) : data.load.status === "draft" ? (
            <Form
              {...props}
              existingDraft={data.load}
              existingCount={data.photos.length}
            />
          ) : (
            <>
              <Text style={s.heading}>Carrier offers</Text>
              <Offers go={go} items={data.offers} api={api} customer />
            </>
          )}
        </>
      ) : name === "booking" ? (
        <View style={s.card}>
          <Text style={s.tag}>{title(data.booking.status)}</Text>
          <Text selectable style={s.sub}>
            Booking {data.booking.id}
          </Text>
          <Shipment
            catalog={catalog}
            load={data.booking.terms}
            id={data.booking.load_id}
          />
          <Text style={s.heading}>PKR {data.booking.agreed_pkr}</Text>
          <Text style={s.sub}>{data.offer.carrier_name}</Text>
          <Text style={s.sub}>
            Estimated pickup {time(data.offer.estimated_pickup)}
            {"\n"}Estimated delivery {time(data.offer.estimated_delivery)}
          </Text>
          <Text style={s.sub}>
            Direct payment offline: {data.booking.arrangement}
            {"\n"}Cancellation: {data.booking.cancellation}
          </Text>
          <Button onPress={() => go("trip", data.booking)}>Trip status</Button>
        </View>
      ) : name === "trip" ? (
        <>
          <View style={s.card}>
            <Text style={s.tag}>{title(data.booking.status)}</Text>
            <Shipment
              catalog={catalog}
              load={data.booking.terms}
              id={data.booking.load_id}
            />
            <Text style={s.heading}>PKR {data.booking.agreed_pkr}</Text>
            <Text style={s.sub}>
              Direct payment · {data.booking.arrangement}
              {"\n"}Cancellation · {data.booking.cancellation}
            </Text>
          </View>
          <Text style={s.heading}>Booking history</Text>
          {!data.events.length && <Text style={s.sub}>No updates yet.</Text>}
          {data.events.map((e) => (
            <View style={s.card} key={e.id}>
              <Text style={s.tag}>
                {e.track} · {title(e.event)}
              </Text>
              <Text style={s.sub}>
                {time(e.created_at)} · {e.party}
              </Text>
              {e.summary && <Text>{e.summary}</Text>}
            </View>
          ))}
        </>
      ) : (
        <>
          {!rows.length && (
            <Text style={s.sub}>
              {name === "bookings"
                ? carrier && active
                  ? "No active bookings."
                  : "No bookings yet."
                : carrier
                  ? "No eligible loads. Check vehicle availability, category and registered capacity in your fleet or Account."
                  : "No shipments yet. Select Post to create one."}
            </Text>
          )}
          {rows.map((r) => (
            <View style={s.card} key={r.id}>
              <Text style={s.tag}>
                {title(r.status)} · #{r.id.slice(0, 8)}
              </Text>
              <Shipment
                catalog={catalog}
                load={r.terms || r}
                id={r.load_id || r.id}
              />
              {r.terms && <Text style={s.heading}>PKR {r.agreed_pkr}</Text>}
              <Button
                label={
                  (r.terms
                    ? "Booking details "
                    : carrier
                      ? "Review and quote "
                      : "View shipment ") + r.id.slice(0, 8)
                }
                onPress={() => go(r.terms ? "booking" : "load", r)}
              >
                {r.terms
                  ? "Booking details"
                  : carrier
                    ? "Review and quote"
                    : "View shipment"}
              </Button>
            </View>
          ))}
        </>
      )}
    </Page>
  );
}
