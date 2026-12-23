import { expect, test } from "@playwright/test";

test.describe("signed out", () => {
  test.use({ storageState: { cookies: [], origins: [] } });

  test("private pages lead to sign-in, and a wrong password is explained", async ({ page }) => {
    await page.goto("/leave");
    await expect(page).toHaveURL(/\/login/);
    await page.getByLabel("Employee ID").fill("E105");
    await page.getByLabel("Password").fill("not-the-password");
    await page.getByRole("button", { name: "Sign in" }).click();
    await expect(page.getByText("Employee ID or password is incorrect.")).toBeVisible();
  });
});

test("the overview shows this employee's records", async ({ page }) => {
  await page.goto("/overview");
  await expect(page.getByRole("meter", { name: "Annual leave remaining" })).toHaveAttribute(
    "aria-valuenow",
    "12",
  );
  await expect(page.getByText("Dell Latitude 7450")).toBeVisible();
  await expect(page.getByText("Daniel Fernandes")).toBeVisible();
});

test("every section loads real data", async ({ page }) => {
  for (const [name, text] of [
    ["My Leave", "Republic Day"],
    ["My Assets", "NX-LT-1042"],
    ["Support Tickets", "INC-"],
    ["Knowledge Base", "Work From Home Policy"],
    ["Settings", "Daniel Fernandes"],
  ] as const) {
    await page.goto("/overview");
    await page.getByRole("navigation").getByRole("link", { name }).click();
    await expect(page.getByRole("heading", { level: 1, name })).toBeVisible();
    await expect(page.locator("main").getByText(text).first()).toBeVisible();
  }
});

test("a ticket can be created from the form", async ({ page }) => {
  await page.goto("/tickets");
  await page.getByRole("button", { name: "New ticket" }).click();
  const subject = `Docking station problem ${Date.now()}`;
  await page.getByLabel("Subject").fill(subject);
  await page.getByLabel("Description").fill("The docking station loses power every hour.");
  await page.getByRole("button", { name: "Create ticket" }).click();
  await expect(page.getByText("has been created")).toBeVisible();
  await expect(page.getByRole("button", { name: subject })).toBeVisible();
});

test("a server problem is shown with a way to retry", async ({ page }) => {
  await page.route("**/api/v1/employee/assets", (route) =>
    route.fulfill({ status: 503, json: { error: { code: "x", message: "Service is down." } } }),
  );
  await page.goto("/assets");
  await expect(page.getByText("Service is down.")).toBeVisible();
  await page.unroute("**/api/v1/employee/assets");
  await page.getByRole("button", { name: "Try again" }).click();
  await expect(page.getByText("NX-LT-1042")).toBeVisible();
});

test("the menu works on a phone, without sideways scrolling", async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 740 });
  for (const path of ["/overview", "/assistant", "/leave", "/assets", "/tickets", "/knowledge", "/settings"]) {
    await page.goto(path);
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    await expect(page.getByRole("status").filter({ hasText: "Loading" })).toHaveCount(0);
    const overflow = await page.evaluate(() => {
      const main = document.querySelector("main")!;
      return main.scrollWidth - main.clientWidth;
    });
    expect(overflow, path).toBeLessThanOrEqual(0);
  }
  await page.getByRole("button", { name: "Open menu" }).click();
  await page.getByRole("link", { name: "Knowledge Base" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Knowledge Base" })).toBeVisible();
});
