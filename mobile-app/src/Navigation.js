import React, { useState, useEffect } from "react";
import { View, Text, BackHandler, ActivityIndicator } from "react-native";
import { s, Page, Button, ErrorText } from "./ui";
import { Screens } from "./Screens";

export default function Navigation({
  api,
  user,
  grants,
  choices,
  logout,
  reload,
}) {
  const [scope, choose] = useState(choices.length === 1 ? choices[0] : null);
  const [stack, set] = useState(["loads"]),
    [version, bump] = useState(0);
  const [catalog, save] = useState(null),
    [error, fail] = useState("");
  const [filters, setFilters] = useState({});
  const back = () => set((x) => x.slice(0, -1));
  useEffect(() => {
    const sub = BackHandler.addEventListener("hardwareBackPress", () => {
      if (stack.length <= 1) return false;
      back();
      return true;
    });
    return () => sub.remove();
  }, [stack.length]);
  useEffect(() => {
    const ctrl = new AbortController();
    fail("");
    Promise.all(
      ["/locations", "/vehicle-categories"].map((p) =>
        api.list(p, ctrl.signal),
      ),
    )
      .then(([cities, categories]) => {
        if (!ctrl.signal.aborted) save({ cities, categories });
      })
      .catch((e) => {
        if (!ctrl.signal.aborted) fail(e.message);
      });
    return () => ctrl.abort();
  }, [version]);
  const tab = (name) => set([name]);
  const go = (name, row) => set((x) => [...x, { name, row }]);
  const top = stack.at(-1),
    name = top.name || top;
  const account = (
    <Page>
      <Text style={s.title}>{user.full_name}</Text>
      <Text style={s.sub}>{user.email}</Text>
      <Text style={s.tag}>Choose workspace</Text>
      {choices.map((c) => (
        <Button
          key={c.carrier || "customer"}
          quiet={scope !== c}
          onPress={() => {
            setFilters({});
            choose(c);
            tab("loads");
          }}
        >
          {c.name}
        </Button>
      ))}
      {!choices.length && (
        <Text style={s.sub}>
          No mobile marketplace workspace is available. Check your roles on the
          web.
        </Text>
      )}
      <Text style={s.sub}>
        {[
          ...new Set([
            ...grants.global_roles,
            ...grants.memberships.flatMap((m) => m.roles),
          ]),
        ].join(" · ")}
        {"\n"}Fleet and administration tools are available on the web.
      </Text>
      {scope?.carrier && scope.carrier === user.personal_carrier_id && (
        <Button quiet onPress={() => go("vehicles")}>
          Personal vehicles
        </Button>
      )}
      <Button quiet onPress={reload}>
        Refresh access
      </Button>
      <Button quiet onPress={logout}>
        Sign out
      </Button>
    </Page>
  );
  if (!scope) return account;
  const tabs = [
    ["loads", scope.carrier ? "Browse" : "Loads"],
    ...(scope.carrier ? [["offers", "Offers"]] : [["post", "Post"]]),
    ["bookings", "Trips"],
    ["account", "Account"],
  ];
  return (
    <>
      <View style={s.header}>
        <View style={s.row}>
          <Text style={s.brand}>Dispatch AI</Text>
          <Text style={s.light}>{scope.name}</Text>
        </View>
        {stack.length > 1 && (
          <Button quiet onPress={back}>
            ← Back
          </Button>
        )}
      </View>
      {name === "account" ? (
        account
      ) : error ? (
        <Page>
          <ErrorText value={error} />
          <Button onPress={() => bump((x) => x + 1)}>Retry</Button>
        </Page>
      ) : !catalog ? (
        <ActivityIndicator style={{ flex: 1 }} />
      ) : (
        <Screens
          key={[scope.carrier, name, top.row?.id].join(":")}
          filters={filters}
          apply={setFilters}
          api={api}
          carrier={scope.carrier}
          catalog={catalog}
          name={name}
          row={top.row}
          tab={tab}
          go={go}
        />
      )}
      <View style={s.tabs}>
        {tabs.map(([key, title]) => (
          <Button
            key={key}
            style={{ flex: 1, paddingHorizontal: 2 }}
            selected={stack[0] === key}
            quiet={stack[0] !== key}
            onPress={() => tab(key)}
          >
            {title}
          </Button>
        ))}
      </View>
    </>
  );
}
