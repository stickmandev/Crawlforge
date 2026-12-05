import { expect, test } from "@playwright/test";
import { installMockApi, makeJob } from "./fixtures/mock-api";

test.beforeEach(async ({ page }) => {
  await installMockApi(page, {
    initialJobs: [makeJob({ id: "job-nav", name: "nav-job", status: "succeeded" })],
  });
});

test("primary nav reaches overview, jobs, and proxies", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByTestId("overview-loading")).toBeHidden({ timeout: 15_000 });
  await expect(page.getByRole("heading", { name: "Operations pulse" })).toBeVisible();

  await page.getByTestId("nav-jobs").click();
  await expect(page).toHaveURL(/\/jobs$/);
  await expect(page.getByRole("heading", { name: "Jobs" })).toBeVisible();
  await expect(page.getByTestId("jobs-loading")).toBeHidden();

  await page.getByTestId("nav-proxies").click();
  await expect(page).toHaveURL(/\/proxies$/);
  await expect(page.getByRole("heading", { name: "Proxies" })).toBeVisible();
  await expect(page.getByTestId("proxies-loading")).toBeHidden();

  await page.getByTestId("nav-overview").click();
  await expect(page).toHaveURL(/\/$/);
  await expect(page.getByRole("heading", { name: "Operations pulse" })).toBeVisible();
});
