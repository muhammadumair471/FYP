// Fictional test identities and prices. Run via scripts.test_auth --live-market.
import { randomUUID } from "node:crypto";
import { chromium, expect } from "@playwright/test";
import { createServer } from "vite";

if (
  process.env.DISPATCH_AUTH_TEST !== "1" ||
  !/^http:\/\/127\.0\.0\.1:\d+$/.test(process.env.DISPATCH_API_TARGET)
)
  throw Error("Use scripts.test_auth --live-market");

const site = await createServer({
  server: { host: "127.0.0.1", port: 15173, strictPort: true },
});
const baseURL = "http://127.0.0.1:15173";
const customer = "/dashboard/customer/personal";
const carrier = "/dashboard/transporter/personal";
const day = new Date(Date.now() + 3 * 86400000).toISOString().slice(0, 10);
const field = (page, name) => page.locator('[name="' + name + '"]');
const click = (page, text) => page.getByText(text, { exact: true }).click();
let browser;
let step = "starting Edge";
const failures = [];
const responses = [];
let approvals = 0;
const capture = (page, name) =>
  page.screenshot({
    path: "test-results/live-market/" + name + ".png",
    fullPage: true,
  });
async function account(role) {
  step = "register and sign in as " + role;
  const page = await browser.newPage({ baseURL });
  page.setDefaultTimeout(15000);
  page.on("pageerror", (e) => failures.push(e.message));
  page.on("request", (req) => {
    if (
      req.method() === "POST" &&
      new URL(req.url()).pathname.endsWith("/accept")
    )
      approvals++;
  });
  page.on("response", (r) => {
    const path = new URL(r.url()).pathname;
    if (!path.startsWith("/api/v1/")) return;
    if (r.status() >= 400) {
      console.log(role, path, r.status());
      responses.push([role, path, r.status()]);
    }
  });
  await page.goto("/register");
  await click(page, role);
  await field(page, "full_name").fill("Fictional " + role);
  await field(page, "email").fill(randomUUID() + "@example.com");
  await field(page, "password").fill(randomUUID());
  await page.locator(".auth-form .btn").click();
  await page.waitForURL("**/dashboard");
  console.log(step, "OK");
  return page;
}
try {
  await site.listen();
  browser = await chromium.launch({ channel: "msedge" });
  const c = await account("Customer");
  const t = await account("Transporter");
  step = "publish shipment";
  await c.goto(customer + "/new");
  for (const [name, label] of Object.entries({
    pickup_id: "Lahore · Punjab",
    destination_id: "Faisalabad · Punjab",
    category_id: "Mazda",
  }))
    await field(c, name).selectOption({ label });
  await field(c, "goods_category").selectOption("general");
  for (const [name, value] of Object.entries({
    goods_type: "Fictional test crates",
    weight_kg: "500",
    pickup_address: "Private test depot",
    destination_address: "Private test gate",
    pickup_start: day + "T09:00",
    pickup_end: day + "T12:00",
  }))
    await field(c, name).fill(value);
  await click(c, "Publish shipment");
  await c.getByText("Shipment details").waitFor();
  const id = new URL(c.url()).pathname.split("/").at(-1);
  await capture(c, "shipment");
  console.log(step, "OK", id);
  step = "browse before vehicle registration";
  await t.goto(carrier + "/loads");
  const row = t.locator("article").filter({ hasText: id.slice(0, 8) });
  await row.getByText("Quote a price").waitFor();
  await expect(t.locator("article")).toHaveCount(1);
  await row.getByText("Quote a price").click();
  await field(t, "amount").waitFor();
  await expect(t.locator("body")).not.toContainText("Private test");
  const requirements = "Fictional QA request: provide loading staff at pickup.";
  const offer = async (price) => {
    await field(t, "amount").fill(price);
    await field(t, "pickup").fill(day + "T10:00");
    await field(t, "delivery").fill(day + "T16:00");
    await field(t, "message").fill(requirements);
  };
  await offer("1.25");
  await expect(t.getByText("Add vehicle")).toHaveCount(0);
  step = "submit offer without vehicle";
  await expect(field(t, "amount")).toHaveValue("1.25");
  await expect(field(t, "message")).toHaveValue(requirements);
  await t.getByRole("button", { name: "Submit offer" }).click();
  await t.getByText("Awaiting customer approval").waitFor();
  await capture(t, "submitted");
  await t.getByRole("link", { name: "Revise offer", exact: true }).click();
  console.log(step, "OK");
  step = "revise and review";
  await field(t, "amount").fill("1.35");
  await click(t, "Send revised offer");
  await t.getByText("Awaiting customer approval").waitFor();
  await c.goto(customer + "/loads");
  await click(c, "Review offers");
  await expect(c.locator("article")).toHaveCount(1);
  await expect(c.locator("article")).toContainText("PKR 1.35");
  await expect(c.locator("article")).toContainText(requirements);
  await click(c, "Approve offer");
  await expect(c.getByRole("dialog")).toContainText(requirements);
  await click(c, "Go back");
  expect(approvals).toBe(0);
  await click(c, "Approve offer");
  await expect(c.getByRole("dialog")).toContainText("PKR 1.35");
  await capture(c, "approval");
  console.log(step, "OK");
  step = "approve revised offer";
  await click(c, "Confirm approval");
  await c.getByText("Booking details").waitFor();
  const booking = new URL(c.url()).pathname.split("/").at(-1);
  await c.reload();
  await c.getByText("Booking details").waitFor();
  await expect(c.locator("main")).toContainText("PKR 1.35");
  await expect(c.locator("main")).toContainText("Direct offline payment");
  await expect(c.locator("main")).toContainText(requirements);
  await capture(c, "customer-booking");
  console.log(step, "OK", booking);
  step = "verify the same booking in the carrier account";
  await t.reload();
  await t.locator(".cp-state.accepted").waitFor();
  await t.goto(carrier + "/bookings");
  await t.getByText(/Trip status →/).click();
  await t.getByText("Booking ID " + booking).waitFor();
  await expect(t.locator("main")).toContainText("PKR 1.35");
  await expect(t.locator("main")).toContainText("confirmed");
  await capture(t, "transporter-booking");
  await expect(t.getByText(/No personal vehicle registered/)).toBeVisible();
  step = "register available truck";
  await click(t, "Add vehicle");
  await field(t, "registration").fill("TEST-" + randomUUID().slice(0, 8));
  await field(t, "category_id").selectOption({ label: "Mazda" });
  await field(t, "city_id").selectOption({ label: "Lahore" });
  await field(t, "body_type").fill("Box truck");
  await field(t, "cargo_length_ft").fill("40");
  await field(t, "capacity_kg").fill("600");
  await field(t, "available_from").fill(day);
  await field(t, "available_until").fill(
    new Date(Date.now() + 7 * 86400000).toISOString().slice(0, 10),
  );
  await click(t, "Save");
  const picker = t.getByLabel("Vehicle for pickup");
  await expect(picker).toContainText("Box truck · 40 ft · 600.000 kg");
  await picker.selectOption({ index: 1 });
  await capture(t, "vehicle");
  step = "reserve truck after approval";
  await t.getByRole("button", { name: "Schedule pickup" }).click();
  await t.locator(".cp-state.scheduled").waitFor();
  await c.reload();
  await c.locator(".cp-state.scheduled").first().waitFor();
  console.log(step, "OK, both parties see scheduled");

  await t.goto(carrier + "/loads");
  await t.getByText(/No open loads/).waitFor();
  expect(approvals).toBe(1);
  expect(responses).toEqual([]);
  expect(failures).toEqual([]);
  console.log(step, "OK, booked load removed from feed");
} catch (error) {
  console.error("Failed step:", step);
  for (const ctx of browser?.contexts() || [])
    for (const page of ctx.pages())
      console.error(
        new URL(page.url()).pathname,
        await page.getByRole("alert").allTextContents(),
      );
  throw error;
} finally {
  await browser?.close();
  await site.close();
}
