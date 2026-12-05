import { expect, test } from "@playwright/test";
import { installMockApi } from "./fixtures/mock-api";

test("proxies page shows loading then empty state", async ({ page }) => {
  await installMockApi(page, { proxiesDelayMs: 400 });
  await page.goto("/proxies");
  await expect(page.getByTestId("proxies-loading")).toBeVisible();
  await expect(page.getByTestId("proxies-empty")).toBeVisible();
});

test("proxies page lists registered proxies", async ({ page }) => {
  await installMockApi(page, {
    initialProxies: [
      {
        id: "px-2",
        name: "west",
        scheme: "https",
        host: "west.proxy.test",
        port: 8443,
        has_credentials: true,
        enabled: true,
        status: "degraded",
        health_score: 0.42,
        consecutive_failures: 2,
      },
    ],
  });

  await page.goto("/proxies");
  await expect(page.getByTestId("proxy-row-px-2")).toContainText("west");
  await expect(page.getByTestId("proxy-row-px-2")).toContainText(
    "https://west.proxy.test:8443",
  );
  await expect(page.getByTestId("proxy-row-px-2")).toContainText("credentials on file");
  await expect(page.getByTestId("proxies-empty")).toHaveCount(0);
});
