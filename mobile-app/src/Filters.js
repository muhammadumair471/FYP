import React, { useState } from "react";
import { View } from "react-native";
import { feedPath } from "./market.mjs";
import { Button, Field, Choice, ErrorText, s } from "./ui";

export default function Filters({ catalog, value, apply }) {
  const [open, show] = useState(false),
    [f, set] = useState(value),
    [error, fail] = useState("");
  const cities = catalog.cities.map((c) => [c.id, c.city + " · " + c.province]);
  const bind = (k) => (v) => set((old) => ({ ...old, [k]: v }));
  const choice = (k, title, options) => (
    <Choice
      title={title}
      options={[["", "Any"], ...options]}
      value={f[k] || ""}
      onChange={bind(k)}
    />
  );
  function update(next) {
    try {
      feedPath(next);
      apply(next);
      show(false);
      fail("");
    } catch (e) {
      fail(e.message);
    }
  }
  const count = Object.values(value).filter(Boolean).length;
  return (
    <View style={{ gap: 10 }}>
      <Button
        quiet
        onPress={() => {
          set(value);
          show(!open);
          fail("");
        }}
      >
        {open
          ? "Hide filters"
          : count
            ? "Filters applied · " + count
            : "Filter and sort"}
      </Button>
      {open && (
        <View style={s.card}>
          {choice("pickup_id", "Pickup city", cities)}
          {choice("destination_id", "Destination city", cities)}
          {choice(
            "category_id",
            "Vehicle category",
            catalog.categories
              .filter((c) => c.status === "active")
              .map((c) => [c.id, c.label]),
          )}
          <Field
            title="Pickup date (PKT)"
            placeholder="YYYY-MM-DD"
            value={f.pickup_date || ""}
            onChangeText={bind("pickup_date")}
            maxLength={10}
          />
          {["min", "max"].map((k) => (
            <Field
              key={k}
              keyboardType="decimal-pad"
              title={(k === "min" ? "Minimum" : "Maximum") + " weight (kg)"}
              value={f[k + "_weight_kg"] || ""}
              onChangeText={bind(k + "_weight_kg")}
            />
          ))}
          {choice("sort", "Order", [
            ["newest", "Newest"],
            ["pickup_asc", "Earliest pickup"],
            ["weight_asc", "Lightest"],
            ["weight_desc", "Heaviest"],
          ])}
          <ErrorText value={error} />
          <Button onPress={() => update(f)}>Apply filters</Button>
          <Button quiet onPress={() => update({})}>
            Clear all
          </Button>
        </View>
      )}
    </View>
  );
}
