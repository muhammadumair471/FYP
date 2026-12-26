import React, { useState, useEffect, useRef } from "react";
import {
  AppState,
  Text,
  View,
  ActivityIndicator,
  StatusBar,
} from "react-native";
import { SafeAreaProvider, SafeAreaView } from "react-native-safe-area-context";
import * as SecureStore from "expo-secure-store";
import { client, endpoint, scopes } from "./src/api.mjs";
import { Page, Field, Button, s, ErrorText, Choice, useTask } from "./src/ui";
import Navigation from "./src/Navigation";

const key = "dispatch.ai.access.v1";
const raw = process.env.EXPO_PUBLIC_API_URL;
function Login({ enter, message }) {
  const [signup, toggle] = useState(false),
    [email, mail] = useState(""),
    [password, pass] = useState(""),
    [name, rename] = useState(""),
    [role, select] = useState("customer");
  const { busy, error, run } = useTask();
  async function submit() {
    const base = endpoint(raw, __DEV__),
      { request } = client(base);
    const body = { email: email.trim(), password };
    if (!body.email || !password)
      throw Error("Enter your account email and password.");
    if (signup) {
      if (
        !name.trim() ||
        password.trim().length < 12 ||
        new Set(password).size < 4
      )
        throw Error(
          "Enter a name and at least 12 password characters with four distinct characters.",
        );
      await request("/auth/register", {
        body: { ...body, initial_role: role, full_name: name.trim() },
      });
      toggle(false);
    }
    const data = await request("/auth/login", { body });
    const session = {
      base,
      token: data.access_token,
      until: Date.now() + data.expires_in * 1000,
    };
    await SecureStore.setItemAsync(key, JSON.stringify(session), {
      keychainAccessible: SecureStore.WHEN_UNLOCKED_THIS_DEVICE_ONLY,
    });
    enter(session);
  }
  return (
    <Page>
      <View style={[s.header, { borderRadius: 20, paddingVertical: 30 }]}>
        <Text style={s.light}>DISPATCH AI / PAKISTAN</Text>
        <Text style={[s.title, { color: "white" }]}>
          {signup ? "Create your account" : "Welcome back"}
        </Text>
      </View>
      <ErrorText value={message} />
      {signup && (
        <>
          <Field
            title="Full name"
            value={name}
            onChangeText={rename}
            maxLength={120}
          />
          <Choice
            title="Starting role"
            options={[
              ["customer", "Customer"],
              ["transporter", "Transporter"],
            ]}
            value={role}
            onChange={select}
          />
        </>
      )}
      <Field
        title="Email"
        value={email}
        onChangeText={mail}
        keyboardType="email-address"
        autoCorrect={false}
      />
      <Field
        title="Password"
        secureTextEntry
        value={password}
        onChangeText={pass}
        maxLength={128}
      />
      <ErrorText value={error} />
      <Button disabled={busy} onPress={() => run(submit)}>
        {busy ? "Please wait…" : signup ? "Register" : "Sign in"}
      </Button>
      <Button quiet disabled={busy} onPress={() => toggle(!signup)}>
        {signup ? "Back to sign in" : "Create account"}
      </Button>
    </Page>
  );
}
function Session() {
  const [session, set] = useState(undefined),
    [message, warn] = useState(""),
    [profile, show] = useState(null),
    [retry, bump] = useState(0),
    [error, fail] = useState("");
  const current = useRef(null);
  function enter(x) {
    current.current = x;
    set(x);
    warn("");
    fail("");
  }
  async function clear(x, reason) {
    if (current.current !== x) return;
    current.current = null;
    show(null);
    set(undefined);
    try {
      await SecureStore.deleteItemAsync(key);
      warn(reason);
    } catch {
      warn(
        "Secure storage could not be cleared. Clear app data before sharing this device.",
      );
    }
    set(null);
  }
  useEffect(() => {
    (async () => {
      try {
        const base = endpoint(raw, __DEV__);
        const entry = JSON.parse(
          (await SecureStore.getItemAsync(key)) || "null",
        );
        if (entry && entry.base === base && entry.until > Date.now())
          enter(entry);
        else {
          await SecureStore.deleteItemAsync(key);
          enter(null);
        }
      } catch (e) {
        warn(e.message);
        set(null);
      }
    })();
  }, []);
  useEffect(() => {
    if (!session) return;
    const expire = () => clear(session, "Session expired. Sign in again.");
    const timer = setTimeout(expire, Math.max(0, session.until - Date.now()));
    const listener = AppState.addEventListener("change", (state) => {
      if (state === "active" && Date.now() >= session.until) expire();
    });
    const api = client(session.base, session.token, expire);
    const ctrl = new AbortController(),
      signal = ctrl.signal;
    fail("");
    show(null);
    (async () => {
      const [user, grants] = await Promise.all(
        ["/users/me", "/users/me/roles"].map((p) => api.request(p, { signal })),
      );
      const companies = grants.memberships.some((m) => m.can_bid)
        ? await api.list("/companies", signal)
        : [];
      if (!signal.aborted && current.current === session)
        show({ api, user, grants, choices: scopes(user, grants, companies) });
    })().catch((e) => {
      if (!signal.aborted) fail(e.message);
    });
    return () => {
      clearTimeout(timer);
      listener.remove();
      ctrl.abort();
    };
  }, [session, retry]);
  if (session === null) return <Login enter={enter} message={message} />;
  const logout = () => clear(session, "Signed out on this device.");
  if (profile)
    return (
      <Navigation
        {...profile}
        logout={logout}
        reload={() => bump((x) => x + 1)}
      />
    );
  if (error && session)
    return (
      <Page>
        <ErrorText value={error} />
        <Button onPress={() => bump((x) => x + 1)}>Retry</Button>
        <Button quiet onPress={logout}>
          Sign out
        </Button>
      </Page>
    );
  return <ActivityIndicator style={{ flex: 1 }} color="#007655" />;
}
export default function App() {
  return (
    <SafeAreaProvider>
      <SafeAreaView style={s.page}>
        <StatusBar barStyle="dark-content" />
        <Session />
      </SafeAreaView>
    </SafeAreaProvider>
  );
}
