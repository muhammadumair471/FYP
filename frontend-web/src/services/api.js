import axios from "axios";

const baseURL = import.meta.env.VITE_API_BASE_URL || "/api/v1";
const endpoint = new URL(baseURL, location.origin);
if (
  endpoint.protocol !== "https:" &&
  !(
    endpoint.protocol === "http:" &&
    ["localhost", "127.0.0.1", "[::1]"].includes(endpoint.hostname)
  )
)
  throw Error("Use HTTPS for Dispatch AI");
const settings = {
  baseURL,
  timeout: 15000,
  withCredentials: true,
  headers: { Accept: "application/json" },
};
const auth = axios.create(settings);
export const api = axios.create(settings);

const key = "dispatch.csrf";
let csrf;
try {
  csrf = sessionStorage.getItem(key);
} catch {
  /* Memory-only session when storage is blocked. */
}
let token,
  timer,
  refreshing,
  generation = 0;
let snapshot = { state: csrf ? "loading" : "guest" };
const listeners = new Set();
export const session = {
  subscribe(fn) {
    listeners.add(fn);
    return () => listeners.delete(fn);
  },
  read: () => snapshot,
};
function publish(next) {
  snapshot = next;
  listeners.forEach((fn) => fn());
}
function save(value) {
  csrf = value;
  try {
    if (value) sessionStorage.setItem(key, value);
    else sessionStorage.removeItem(key);
  } catch {
    /* Storage is optional. */
  }
}
function clear(message = "") {
  generation++;
  clearTimeout(timer);
  token = null;
  save(null);
  publish({ state: "guest", message });
}
const channel =
  typeof BroadcastChannel === "function"
    ? new BroadcastChannel("dispatch.session")
    : null;
if (channel)
  channel.onmessage = () => {
    if (csrf || token)
      clear("Your session changed in another tab. Please log in again.");
  };
const lock = (fn) =>
  navigator.locks ? navigator.locks.request("dispatch.refresh", fn) : fn();
function install(data) {
  token = data.access_token;
  save(data.csrf_token);
  clearTimeout(timer);
  // Avoid rapid rotations at the end of the absolute session lifetime.
  timer = setTimeout(
    () => renew().catch(() => {}),
    Math.max(
      1000,
      (data.expires_in > 30 ? data.expires_in - 15 : data.expires_in) * 1000,
    ),
  );
}
function renew() {
  if (refreshing) return refreshing;
  const current = generation;
  refreshing = lock(async () => {
    if (!csrf || current !== generation) throw Error("Session ended");
    try {
      const { data } = await auth.post(
        "/auth/refresh",
        {},
        { headers: { "X-CSRF-Token": csrf } },
      );
      if (current !== generation) throw Error("Session changed");
      install(data);
    } catch (err) {
      if (current === generation)
        clear(
          err.response?.status === 401 || err.response?.status === 403
            ? "Session expired. Please log in again."
            : "Session refresh failed. Please log in again.",
        );
      throw err;
    }
  }).finally(() => {
    refreshing = null;
  });
  return refreshing;
}
api.interceptors.request.use((config) => {
  if (
    !token ||
    !config.url.startsWith("/") ||
    config.url.startsWith("//") ||
    config.baseURL !== baseURL ||
    new URL(api.getUri(config), location.origin).origin !== endpoint.origin
  )
    throw Error("Invalid session or destination");
  config.session = generation;
  config.headers.Authorization = "Bearer " + token;
  return config;
});
api.interceptors.response.use(
  (response) => {
    if (response.config.session !== generation) throw Error("Session changed");
    return response;
  },
  async (err) => {
    const config = err.config;
    if (err.response?.status !== 401 || config?.session !== generation)
      throw err;
    if (config.retried) {
      clear("Session expired. Please log in again.");
      throw err;
    }
    if (config.headers.Authorization === "Bearer " + token) await renew();
    if (config.session !== generation || config.method !== "get") throw err;
    return api({ ...config, retried: true });
  },
);

export async function loadProfile() {
  const current = generation;
  publish({ state: "loading" });
  try {
    const [me, roles] = await Promise.all([
      api.get("/users/me"),
      api.get("/users/me/roles"),
    ]);
    if (current === generation)
      publish({ state: "ready", user: me.data, grants: roles.data });
  } catch {
    if (current === generation) publish({ state: "error" });
  }
}
export async function signIn(credentials) {
  const current = ++generation;
  await lock(async () => {
    const { data } = await auth.post("/auth/login", credentials);
    if (current !== generation) return;
    install(data);
    channel?.postMessage("changed");
  });
  if (current === generation) await loadProfile();
}
export const register = (body) => auth.post("/auth/register", body);
export async function signOut() {
  publish({ state: "loading" });
  await lock(async () => {
    const proof = csrf;
    clearTimeout(timer);
    generation++;
    token = null;
    save(null);
    let message = "";
    try {
      if (proof)
        await auth.post(
          "/auth/logout",
          {},
          { headers: { "X-CSRF-Token": proof } },
        );
    } catch {
      message = "Signed out here. Server logout could not be confirmed.";
    }
    channel?.postMessage("changed");
    clear(message);
  });
}
if (csrf)
  renew()
    .then(loadProfile)
    .catch(() => {});
