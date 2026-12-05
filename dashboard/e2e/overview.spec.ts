import { expect, test } from "@playwright/test";
import { installMockApi, makeJob } from "./fixtures/mock-api";

test("overview shows loading then stats and job links", async ({ page }) => {
  await installMockApi(page, {
    overviewDelayMs: 400,
    initialJobs: [makeJob({ id: "ov-1", name: "pulse-job", status: "succeeded" })],
    initialProxies: [
      {
        id: "px-1",
        name: "edge",
        scheme: "http",
        host: "proxy.example",
        port: 8080,
        has_credentials: false,
        enabled: true,
        status: "healthy",
        health_score: 0.91,
        consecutive_failures: 0,
      },
    ],
  });

  await page.goto("/");
  await expect(page.getByTestId("overview-loading")).toBeVisible();
  await expect(page.getByTestId("stat-jobs")).toContainText("1");
  await expect(page.getByTestId("stat-proxies")).toContainText("1");
  await expect(page.getByTestId("overview-jobs-table")).toContainText("pulse-job");

  await page.getByTestId("overview-job-ov-1").click();
  await expect(page).toHaveURL(/\/jobs\/ov-1$/);
  await expect(page.getByTestId("job-detail-name")).toHaveText("pulse-job");
});

test("overview surfaces API errors", async ({ page }) => {
  await installMockApi(page, { failOverview: true });
  await page.goto("/");
  await expect(page.getByTestId("overview-error")).toContainText("overview failed");
});
