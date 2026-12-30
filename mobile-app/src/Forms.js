import React, { useState, useMemo, useRef, useEffect } from "react";
import { Text, View } from "react-native";
import { randomUUID } from "expo-crypto";
import { Photos } from "./Photos";
import { finishDraft } from "./market.mjs";
import { writer, shipment, quote } from "./api.mjs";
import { Button, Choice, Field, ErrorText, s, useTask } from "./ui";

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
export function Form({
  api,
  catalog,
  load,
  carrier,
  tab,
  existingDraft,
  existingCount = 0,
}) {
  const [f, set] = useState({}),
    [draft, save] = useState(existingDraft),
    [photos, setPhotos] = useState([]);
  const { run, busy, error } = useTask();
  const mounted = useRef(true);
  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
    };
  }, []);
  const send = useMemo(() => writer(api.request, randomUUID), [api]);
  const bind = (k) => (v) => set((old) => ({ ...old, [k]: v }));
  const field = (k, title, props = {}) => (
    <Field title={title} value={f[k] || ""} onChangeText={bind(k)} {...props} />
  );
  const choice = (k, title, options) => (
    <Choice title={title} value={f[k]} onChange={bind(k)} options={options} />
  );
  const cities = catalog.cities.map((c) => [c.id, c.city + " · " + c.province]);
  async function submit() {
    if (load)
      await send("/loads/" + load.id + "/offers", quote(f, load), carrier);
    else {
      const record = draft || (await send("/loads", shipment(f)));
      if (!mounted.current) return;
      save(record);
      await finishDraft({
        request: api.request,
        send,
        id: record.id,
        photos,
        alive: () => mounted.current,
        progress: (key) =>
          setPhotos((rows) =>
            rows.map((p) => (p.key === key ? { ...p, saved: true } : p)),
          ),
      });
    }
    if (mounted.current) tab(load ? "offers" : "loads");
  }
  return (
    <View style={s.card}>
      <Text style={s.heading}>
        {load ? "Submit an offer" : "Post a shipment"}
      </Text>
      {load && (
        <Text style={s.sub}>
          Submitting an offer requires an available vehicle matching the category,
          weight and pickup date.
        </Text>
      )}
      {draft ? (
        <Text style={s.sub}>
          Draft saved. Add optional photos and publish when ready.
        </Text>
      ) : (
        <View pointerEvents={busy ? "none" : "auto"} style={{ gap: 14 }}>
          {load ? (
            field("price", "Offer amount (PKR)", {
              keyboardType: "decimal-pad",
            })
          ) : (
            <>
              {choice("pickup_id", "Pickup city", cities)}
              {field("pickup_address", "Private pickup address", {
                maxLength: 300,
              })}
              {choice("destination_id", "Destination city", cities)}
              {field("destination_address", "Private destination address", {
                maxLength: 300,
              })}
              {choice(
                "goods_category",
                "Goods category",
                goods.map((g) => [g, g]),
              )}
              {field("goods_type", "Private goods description", {
                maxLength: 500,
              })}
              {field("weight", "Weight (kg)", { keyboardType: "decimal-pad" })}
              {choice(
                "category_id",
                "Required vehicle",
                catalog.categories
                  .filter((c) => c.status === "active")
                  .map((c) => [c.id, c.label]),
              )}
            </>
          )}
          <Text style={s.tag}>Pakistan time · 24 hour</Text>
          {field("start", load ? "Estimated pickup" : "Pickup window starts", {
            placeholder: "YYYY-MM-DD HH:mm",
            maxLength: 16,
          })}
          {field("end", load ? "Estimated delivery" : "Pickup window ends", {
            placeholder: "YYYY-MM-DD HH:mm",
            maxLength: 16,
          })}
          {field(
            "notes",
            load
              ? "Notes without contacts (optional)"
              : "Handling notes (optional)",
            { multiline: true, maxLength: load ? 1000 : 1500 },
          )}
        </View>
      )}
      {!load && (
        <Photos
          existing={existingCount}
          photos={photos}
          set={setPhotos}
          busy={busy}
          error={error}
          run={run}
        />
      )}
      <ErrorText value={error} />
      <Button disabled={busy} onPress={() => run(submit)}>
        {busy
          ? "Saving…"
          : load
            ? "Submit offer"
            : draft
              ? "Publish draft"
              : "Save and publish"}
      </Button>
    </View>
  );
}
