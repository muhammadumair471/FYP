import React, { useMemo, useState } from "react";
import { Text, View } from "react-native";
import { randomUUID } from "expo-crypto";
import { writer, pkt } from "./api.mjs";
import { Button, Field, Choice, s, ErrorText, useTask } from "./ui";

export default function Vehicles({ api, catalog, rows, refresh }) {
  const [values, set] = useState({});
  const send = useMemo(() => writer(api.request, randomUUID), [api]);
  const { busy, error, run } = useTask();
  const bind = (k) => (v) => set((old) => ({ ...old, [k]: v }));
  const field = (k, title, props = {}) => (
    <Field
      title={title}
      value={values[k] || ""}
      onChangeText={bind(k)}
      {...props}
    />
  );
  async function save() {
    if (!values.registration?.trim() || !values.city_id || !values.category_id)
      throw Error("Complete the registration, city and category.");
    if (
      !/^\d{1,9}(\.\d{1,3})?$/.test(values.capacity_kg) ||
      +values.capacity_kg <= 0
    )
      throw Error(
        "Enter the actual registered capacity in positive kilograms.",
      );
    if (
      pkt(values.available_from + " 00:00") >=
      pkt(values.available_until + " 00:00")
    )
      throw Error("End date must follow start date.");
    await send("/users/me/vehicles", values);
    refresh();
  }
  return (
    <>
      {rows.map((v) => (
        <View key={v.id} style={s.card}>
          <Text style={s.heading}>
            {v.registration} · {v.capacity_kg} kg
          </Text>
          <Text style={s.sub}>
            {v.status} · {v.available_from} to {v.available_until} (exclusive)
          </Text>
        </View>
      ))}
      <View style={s.card}>
        <Text style={s.heading}>Register personal vehicle</Text>
        {field("registration", "Registration", { maxLength: 40 })}
        <Choice
          title="Vehicle category"
          options={catalog.categories
            .filter((c) => c.status === "active")
            .map((c) => [c.id, c.label])}
          value={values.category_id}
          onChange={bind("category_id")}
        />
        {field("capacity_kg", "Registered capacity (kg)", {
          keyboardType: "decimal-pad",
        })}
        <Choice
          title="Current city"
          options={catalog.cities.map((c) => [c.id, c.city])}
          value={values.city_id}
          onChange={bind("city_id")}
        />
        {field("available_from", "Available from", {
          placeholder: "YYYY-MM-DD",
        })}
        {field("available_until", "Available until (exclusive)", {
          placeholder: "YYYY-MM-DD",
        })}
        <ErrorText value={error} />
        <Button disabled={busy} onPress={() => run(save)}>
          Save vehicle
        </Button>
      </View>
    </>
  );
}
