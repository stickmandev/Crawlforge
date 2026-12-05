import { expect, test } from "@playwright/test";
import { installMockApi, makeJob } from "./fixtures/mock-api";

test("shows loading then empty state", async ({ page }) => {
  await installMockApi(page, { listDelayMs: 400 });
  await page.goto("/jobs");
  await expect(page.getByTestId("jobs-loading")).toBeVisible();
  await expect(page.getByTestId("jobs-empty")).toBeVisible();
  await expect(page.getByTestId("jobs-loading")).toBeHidden();
});

test("run job shows starting state, prevents double submit, and lists the job", async ({
  page,
}) => {
  const mock = await installMockApi(page, {
    createDelayMs: 800,
    createStatus: "running",
  });

  await page.goto("/jobs");
  await expect(page.getByTestId("jobs-empty")).toBeVisible();

  await page.getByTestId("job-name").fill("demo-scrape");
  await page.getByTestId("job-url").fill("https://books.toscrape.com");

  const runButton = page.getByTestId("run-job");
  await runButton.click();

  await expect(runButton).toBeDisabled();
  await expect(runButton).toContainText("Starting…");
  await expect(page.getByTestId("jobs-status")).toContainText("Starting job…");

  // Second click while busy must not create another job.
  await runButton.click({ force: true });
  await expect
    .poll(() => mock.getCreateCount(), { timeout: 5_000 })
    .toBe(1);

  await expect(page.getByTestId("jobs-table")).toBeVisible({ timeout: 10_000 });
  await expect(page.getByTestId("job-link-job-1")).toHaveText("demo-scrape");
  await expect(page.getByTestId("job-row-job-1")).toHaveAttribute(
    "data-active",
    "true",
  );
  await expect(page.getByTestId("job-row-job-1").getByText("in progress")).toBeVisible();
  await expect(runButton).toBeEnabled();
  await expect(runButton).toHaveText("Run job");

  await expect(page.getByTestId("job-row-job-1")).toHaveAttribute(
    "data-active",
    "false",
    { timeout: 10_000 },
  );
  await expect(page.getByTestId("jobs-status")).toContainText(
    /finished|succeeded|In-progress jobs finished/i,
  );
});

test("status filter only shows matching jobs", async ({ page }) => {
  await installMockApi(page, {
    initialJobs: [
      makeJob({ id: "ok-1", name: "ok-job", status: "succeeded" }),
      makeJob({
        id: "run-1",
        name: "live-job",
        status: "running",
        result_outcome: null,
        completed_at: null,
      }),
    ],
  });

  await page.goto("/jobs");
  await expect(page.getByText("ok-job")).toBeVisible();
  await expect(page.getByText("live-job")).toBeVisible();

  await page.getByTestId("job-status-filter").selectOption("running");
  await expect(page.getByTestId("jobs-status")).toContainText(/Updating filter|Watching/i);
  await expect(page.getByText("live-job")).toBeVisible();
  await expect(page.getByText("ok-job")).toHaveCount(0);

  await page.getByTestId("job-status-filter").selectOption("succeeded");
  await expect(page.getByText("ok-job")).toBeVisible();
  await expect(page.getByText("live-job")).toHaveCount(0);
});

test("create failure surfaces an error and re-enables the button", async ({ page }) => {
  await installMockApi(page, { failCreate: true });
  await page.goto("/jobs");
  await expect(page.getByTestId("jobs-empty")).toBeVisible();

  await page.getByTestId("run-job").click();
  await expect(page.getByTestId("jobs-error")).toContainText("create failed");
  await expect(page.getByTestId("run-job")).toBeEnabled();
});

test("job row opens detail page", async ({ page }) => {
  await installMockApi(page, {
    initialJobs: [makeJob({ id: "detail-1", name: "open-me", status: "succeeded" })],
  });
  await page.goto("/jobs");
  await page.getByTestId("job-link-detail-1").click();
  await expect(page).toHaveURL(/\/jobs\/detail-1$/);
  await expect(page.getByTestId("job-detail-name")).toHaveText("open-me");
});
