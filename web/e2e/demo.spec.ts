import { expect, test, type Page } from "@playwright/test";
import { readFile } from "node:fs/promises";

/** Browser errors fail the test, and so does a page that scrolls sideways. */
const problems = new WeakMap<Page, string[]>();
test.beforeEach(({ page }) => {
  const seen: string[] = [];
  problems.set(page, seen);
  page.on("pageerror", (e) => seen.push(e.message));
  page.on("console", (m) => { if (m.type() === "error") seen.push(m.text()); });
});
test.afterEach(({ page }) => expect(problems.get(page)).toEqual([]));

async function noSidewaysScroll(page: Page) {
  expect(await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)).toBeLessThanOrEqual(0);
}

async function openDemo(page: Page) {
  await page.goto("/");
  await page.getByRole("button", { name: "Open the live demo" }).first().click();
  await expect(page.getByRole("heading", { name: "Daily opportunities" })).toBeVisible();
}

test("the calculator changes its verdict as the price falls", async ({ page }) => {
  await page.goto("/");
  const calculator = page.locator("#calculator");
  await expect(calculator.getByText("You keep per sale")).toBeVisible();
  await expect(calculator.getByText("Source", { exact: true })).toBeVisible();
  await calculator.getByLabel("You sell it for").fill("8");
  await expect(calculator.getByText("You lose per sale")).toBeVisible();
  await expect(calculator.getByText("Skip", { exact: true })).toBeVisible();
  await noSidewaysScroll(page);
});

test("a visitor can open the demo and use every area", async ({ page }) => {
  await openDemo(page);
  await noSidewaysScroll(page);
  await page.getByRole("link", { name: /Silicone Baking Mat/ }).filter({ visible: true }).click();
  await expect(page.getByRole("heading", { name: "What should you charge?" })).toBeVisible();
  const chart = page.getByRole("slider", { name: /Profit per sale by selling price/ });
  const today = await chart.getAttribute("aria-valuenow");
  await chart.press("ArrowRight");
  expect(Number(await chart.getAttribute("aria-valuenow"))).toBeGreaterThan(Number(today));
  await noSidewaysScroll(page);

  for (const [path, text] of [["/watchlist", "Alerts"], ["/sentinel", "Losing money"], ["/workspaces", "Northwind Goods"], ["/settings", "Your costs"]]) {
    await page.goto(path);
    await expect(page.getByRole("main").getByText(text).first()).toBeVisible();
    await noSidewaysScroll(page);
  }
});

test("products can be compared and downloaded", async ({ page }) => {
  await openDemo(page);
  const boxes = page.getByRole("checkbox").filter({ visible: true });
  await boxes.nth(0).check();
  await boxes.nth(1).check();

  const download = page.waitForEvent("download");
  await page.getByRole("button", { name: "Download CSV" }).click();
  expect(await readFile(await (await download).path(), "utf8")).toContain('"Profit per sale"');

  await page.getByRole("link", { name: "Compare 2" }).click();
  await expect(page.getByRole("columnheader")).toHaveCount(3);
  await expect(page.getByText("You keep per sale")).toBeVisible();
  await noSidewaysScroll(page);
});

test("someone can sign up and check a product", async ({ page }, info) => {
  await page.goto("/signup");
  await page.getByLabel("Name").fill("Test Seller");
  await page.getByLabel("Email").fill(`seller-${info.project.name}-${info.retry}@example.com`);
  await page.getByLabel("Password").fill("a-long-password-1");
  await page.getByRole("button", { name: /Create/ }).click();
  await page.waitForURL("**/onboarding");
  await page.getByRole("button", { name: "Show my opportunities" }).click();
  await page.waitForURL("**/feed");
  await page.goto("/search");
  await page.getByPlaceholder(/dog harness/).fill("yoga mat");
  await page.getByRole("button", { name: "Check profit" }).click();
  await expect(page.getByRole("link", { name: /yoga mat/i }).filter({ visible: true }).first()).toBeVisible({ timeout: 20_000 });
});
