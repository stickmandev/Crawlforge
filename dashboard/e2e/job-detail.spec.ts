import { expect, test } from "@playwright/test";
import { installMockApi, makeJob } from "./fixtures/mock-api";

test("loads job detail and shows loading state first", async ({ page }) => {
  await installMockApi(page, {
    detailDelayMs: 400,
    initialJobs: [makeJob({ id: "d1", name: "detail-job", status: "succeeded" })],
  });

  await page.goto("/jobs/d1");
  await expect(page.getByTestId("job-detail-loading")).toBeVisible();
  await expect(page.getByTestId("job-detail-name")).toHaveText("detail-job");
  await expect(page.getByTestId("job-detail-loading")).toBeHidden();
  await expect(page.getByTestId("cancel-job")).toHaveCount(0);
});

test("cancel action shows cancelling state then updates status", async ({ page }) => {
  await installMockApi(page, {
    initialJobs: [
      makeJob({
        id: "c1",
        name: "cancel-me",
        status: "running",
        result_outcome: null,
        completed_at: null,
      }),
    ],
  });

  await page.goto("/jobs/c1");
  await expect(page.getByTestId("job-in-progress")).toBeVisible();
  const cancel = page.getByTestId("cancel-job");
  await expect(cancel).toBeVisible();
  await cancel.click();
  await expect(cancel).toBeDisabled();
  await expect(cancel).toContainText("Cancelling…");
  await expect(page.getByTestId("job-detail-status")).toContainText("Cancelling job…");
  await expect(page.getByText("cancelled").first()).toBeVisible();
  await expect(page.getByTestId("cancel-job")).toHaveCount(0);
});

test("back link returns to jobs list", async ({ page }) => {
  await installMockApi(page, {
    initialJobs: [makeJob({ id: "b1", name: "back-job", status: "succeeded" })],
  });
  await page.goto("/jobs/b1");
  await page.getByTestId("back-to-jobs").click();
  await expect(page).toHaveURL(/\/jobs$/);
  await expect(page.getByRole("heading", { name: "Jobs" })).toBeVisible();
});
