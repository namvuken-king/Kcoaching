import { expect, test } from "@playwright/test";

const dashboard = process.env.DASHBOARD_URL;

test.skip(!dashboard, "Set DASHBOARD_URL to run E-09 against a running dashboard and API");

test("start and stop stay available", async ({ page }) => {
  await page.goto("/");
  const stop = page.getByRole("button", { name: "Dừng" });
  await expect(stop).toBeEnabled();
  await page.getByRole("button", { name: "Bắt đầu" }).click();
  await expect(page.getByRole("heading", { name: "Trạng thái phiên" })).toBeVisible();
  await stop.click();
  await expect(stop).toBeEnabled();
});
