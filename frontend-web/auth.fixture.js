import { test as base } from "@playwright/test";
export const test = base.extend({
  sessionMock: [
    async ({ page }, use) => {
      const accounts = new Map();
      const state = {
        accounts,
        grants: null,
        rotate: 0,
        expired: false,
        deny: false,
        offline: false,
      };
      let active = null;
      await page.route("**/api/v1/**", async (route) => {
        const request = route.request(),
          path = new URL(request.url()).pathname.slice(7);
        const body = request.postDataJSON();
        const send = (json, status = 200) => route.fulfill({ status, json });
        const tokens = () =>
          send({
            access_token: "fake-bearer-" + state.rotate,
            csrf_token: "proof-" + state.rotate,
            expires_in: 900,
          });
        if (path === "/auth/register") {
          if (accounts.has(body.email)) return send({}, 409);
          accounts.set(body.email, {
            id: crypto.randomUUID(),
            email: body.email,
            full_name: body.full_name,
            roles: [body.initial_role],
            personal_carrier_id: "demo-carrier",
          });
          return send({}, 201);
        }
        if (path === "/auth/login") {
          active = accounts.get(body.email);
          return active ? tokens() : send({}, 401);
        }
        if (path === "/auth/logout") {
          if (state.offline) return send({}, 503);
          active = null;
          return route.fulfill({ status: 204 });
        }
        if (path === "/auth/refresh") {
          if (
            state.expired ||
            !active ||
            request.headers()["x-csrf-token"] !== "proof-" + state.rotate
          )
            return send({}, 401);
          state.rotate++;
          state.deny = false;
          return tokens();
        }
        if (
          !active ||
          state.deny ||
          request.headers().authorization !==
            "Bearer fake-bearer-" + state.rotate
        )
          return send({}, 401);
        if (state.offline) return send({}, 503);
        if (path === "/users/me") return send(active);
        if (path === "/users/me/roles")
          return send(
            state.grants || { global_roles: active.roles, memberships: [] },
          );
        if (path === "/companies")
          return send({ items: [{ id: "firm", name: "Fictional Freight" }] });
        return send({ items: [] });
      });
      await use(state);
    },
    { auto: true },
  ],
});
export { expect } from "@playwright/test";
