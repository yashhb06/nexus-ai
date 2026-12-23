import { readFileSync } from "node:fs";
import { expect, test as setup } from "@playwright/test";

function demoPassword(): string {
  if (process.env.DEMO_PASSWORD) return process.env.DEMO_PASSWORD;
  const match = readFileSync("../.env", "utf8").match(/^DEMO_PASSWORD=(\S+)/m);
  if (!match?.[1]) throw new Error("Set DEMO_PASSWORD or create ../.env");
  return match[1];
}

setup("sign in through the form", async ({ page }) => {
  await page.goto("/login");
  await page.getByLabel("Employee ID").fill("E102");
  await page.getByLabel("Password").fill(demoPassword());
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByRole("heading", { level: 1 })).toContainText("Aarav");
  await page.context().storageState({ path: "test-results/session.json" });
});
