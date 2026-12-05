import { chromium } from "playwright";
import { mkdir } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const outDir = path.resolve(__dirname, "../../docs/screenshots");
const base = process.env.DASHBOARD_URL ?? "http://127.0.0.1:3737";
const api = process.env.API_BASE ?? "http://127.0.0.1:8787";

async function waitForApi() {
  for (let i = 0; i < 30; i += 1) {
    try {
      const res = await fetch(`${api}/health`);
      if (res.ok) return;
    } catch {
      /* retry */
    }
    await new Promise((r) => setTimeout(r, 500));
  }
  throw new Error(`API not reachable at ${api}`);
}

async function ensureDemoJob() {
  const list = await fetch(`${api}/api/v1/jobs`).then((r) => r.json());
  let job =
    list.items?.find(
      (j) => j.status === "succeeded" && j.result_outcome === "success",
    ) ??
    list.items?.find((j) => j.status === "succeeded") ??
    list.items?.[0];
  if (!job) {
    job = await fetch(`${api}/api/v1/jobs`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        name: "readme-demo",
        target_url: "https://example.com",
        start: true,
      }),
    }).then((r) => r.json());
    for (let i = 0; i < 40; i += 1) {
      const fresh = await fetch(`${api}/api/v1/jobs/${job.id}`).then((r) => r.json());
      if (["succeeded", "failed", "cancelled"].includes(fresh.status)) {
        job = fresh;
        break;
      }
      await new Promise((r) => setTimeout(r, 500));
    }
  }
  return job;
}

async function shot(page, name) {
  const file = path.join(outDir, name);
  await page.waitForTimeout(600);
  await page.screenshot({ path: file, fullPage: true });
  console.log("wrote", file);
}

async function main() {
  await mkdir(outDir, { recursive: true });
  await waitForApi();
  const job = await ensureDemoJob();

  const browser = await chromium.launch({ headless: true });
  const page = await browser.newPage({ viewport: { width: 1280, height: 820 } });

  await page.goto(`${base}/`, { waitUntil: "networkidle" });
  await page.getByRole("heading", { name: "Operations pulse" }).waitFor();
  await page.getByTestId("stat-jobs").waitFor({ timeout: 15_000 });
  await shot(page, "overview.png");

  await page.goto(`${base}/jobs`, { waitUntil: "networkidle" });
  await page.getByRole("heading", { name: "Jobs" }).waitFor();
  await page.getByTestId("jobs-table").waitFor({ timeout: 15_000 });
  await shot(page, "jobs.png");

  await page.goto(`${base}/jobs/${job.id}`, { waitUntil: "networkidle" });
  await page.getByTestId("job-detail-name").waitFor({ timeout: 15_000 });
  await shot(page, "job-detail.png");

  await page.goto(`${base}/proxies`, { waitUntil: "networkidle" });
  await page.getByRole("heading", { name: "Proxies" }).waitFor();
  await page.getByTestId("proxies-loading").waitFor({ state: "hidden", timeout: 15_000 });
  await shot(page, "proxies.png");

  await browser.close();
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
