import React, { useState, useMemo, useEffect } from "react";
import { View, Text, ActivityIndicator, Alert } from "react-native";
import { randomUUID } from "expo-crypto";
import { writer } from "./api.mjs";
import { Button, Page, ErrorText, s, useTask } from "./ui";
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
function Publish({ api, id, tab }) {
  const { busy, error, run } = useTask(),
    send = useMemo(() => writer(api.request, randomUUID), [api]);
  return (
    <>
      <ErrorText value={error} />
      <Button
        disabled={busy}
        onPress={() =>
          run(async () => {
            await send("/loads/" + id + "/publish");
            tab("loads");
          })
        }
      >
        Publish draft
      </Button>
    </>
  );
}
function Offers({ items, customer, tab, api }) {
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
              await send("/offers/" + r.id + "/accept", {
                load_id: r.load_id,
                expected_revision: r.revision,
                expected_price_pkr: r.price_pkr,
              });
              tab("bookings");
            }),
        },
      ],
    );
  }
  return (
    <>
      <ErrorText value={error} />
      {!items.length && <Text style={s.sub}>No offers yet.</Text>}
      {items.map((r) => (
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
            <Button disabled={busy} onPress={() => accept(r)}>
              Accept offer
            </Button>
          )}
        </View>
      ))}
    </>
  );
}
async function read({ name, row, api, carrier }, signal) {
  const list = (path) => api.list(path, signal, carrier);
  if (name === "vehicles")
    return { items: await api.list("/users/me/vehicles", signal) };
  if (name === "post") return {};
  if (name === "load") {
    const load = await api.request(
      (carrier ? "/marketplace" : "") + "/loads/" + row.id,
      { signal, carrier },
    );
    const offers = carrier
      ? await list("/offers?load_id=" + row.id + "&status=submitted")
      : load.status === "draft"
        ? []
        : await list("/loads/" + row.id + "/offers");
    return { load, offers };
  }
  if (name === "trip") {
    const path = "/bookings/" + row.id;
    const booking = await api.request(path, { signal, carrier });
    if (carrier && booking.carrier_id !== carrier)
      throw Error("Booking unavailable.");
    return { booking, events: await list(path + "/events") };
  }
  return {
    items: await list(
      name === "loads" && !carrier ? "/users/me/loads" : "/" + name,
    ),
  };
}

export function Screens(props) {
  const { api, carrier, go, tab, catalog, name } = props;
  const [version, bump] = useState(0),
    [result, set] = useState({});
  useEffect(() => {
    const ctrl = new AbortController();
    set({});
    read(props, ctrl.signal)
      .then((data) => {
        if (!ctrl.signal.aborted) set({ data });
      })
      .catch((e) => {
        if (!ctrl.signal.aborted) set({ error: e.message });
      });
    return () => ctrl.abort();
  }, [version]);
  const { data, error } = result;
  const heading = {
    vehicles: "My vehicles",
    loads: carrier ? "Available loads" : "My loads",
    offers: "My offers",
    bookings: "Bookings",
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
      {error ? (
        <ErrorText value={error} />
      ) : !data ? (
        <ActivityIndicator />
      ) : name === "vehicles" ? (
        <Vehicles
          {...props}
          rows={data.items}
          refresh={() => bump((x) => x + 1)}
        />
      ) : name === "post" ? (
        <Form {...props} />
      ) : name === "offers" ? (
        <Offers items={data.items} api={api} tab={tab} />
      ) : name === "load" ? (
        <>
          <View style={s.card}>
            <Text style={s.tag}>
              {data.load.status} · #{data.load.id.slice(0, 8)}
            </Text>
            <Shipment catalog={catalog} load={data.load} id={data.load.id} />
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
            <Publish api={api} id={data.load.id} tab={tab} />
          ) : (
            <>
              <Text style={s.heading}>Carrier offers</Text>
              <Offers items={data.offers} api={api} customer tab={tab} />
            </>
          )}
        </>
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
          {!data.items.length && (
            <Text style={s.sub}>
              {name === "bookings"
                ? "No bookings yet."
                : carrier
                  ? "No eligible loads. Check vehicle availability, category and registered capacity in your fleet or Account."
                  : "No shipments yet. Select Post to create one."}
            </Text>
          )}
          {data.items.map((r) => (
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
              <Button onPress={() => go(r.terms ? "trip" : "load", r)}>
                {r.terms
                  ? "Trip status"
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
