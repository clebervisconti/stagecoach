import { mkdirSync } from "node:fs";
import { expect, test, type Page } from "@playwright/test";
import { mockStagecoachApi, SESSION_ID } from "./helpers.ts";
import { sessionCookie } from "./session-cookie.ts";

const OUT = "/opt/cursor/artifacts/craft";

test.describe("studio craft screenshots", () => {
  test.skip(process.env.CRAFT_SHOTS !== "1", "Set CRAFT_SHOTS=1 to capture review screenshots");

  test("capture the craft-bar screens", async ({ page }) => {
    test.setTimeout(180_000);
    mkdirSync(OUT, { recursive: true });
    let list: "empty" | "filled" = "empty";

    await mockStagecoachApi(page, { language: "en", title: "Quarterly product update" });
    await page.route("**/api/stagecoach/**", async (route) => {
      const url = new URL(route.request().url());
      const path = url.pathname.replace(/^\/api\/stagecoach/, "");
      const method = route.request().method();
      if (method === "GET" && path === "/auth/apple/config") {
        return json(route, { enabled: true });
      }
      if (method === "GET" && path === "/sessions") {
        const sessions = list === "filled"
          ? [row(SESSION_ID, "Quarterly product update", "ready", "exec_briefing", "2026-11-12T15:00:00Z", 74)]
          : [];
        return json(route, { sessions });
      }
      if (method === "GET" && path === `/sessions/${SESSION_ID}`) {
        return json(route, readySession());
      }
      if (method === "GET" && path === "/account/usage") {
        return json(route, {
          storage_bytes: 1.2e9,
          monthly_seconds: 1800,
          active_jobs: 0,
          limits: { storage_bytes: 5e9, monthly_seconds: 7200, active_jobs: 2 },
        });
      }
      if (method === "GET" && path === "/account/readiness") {
        return json(route, { self_serve_open: false, online_modes_enabled: false, gates: {} });
      }
      if (method === "GET" && path === "/admin/users") {
        return json(route, {
          users: [
            {
              id: "11111111-1111-4111-8111-111111111102",
              email: "admin@example.com",
              name: "Admin Example",
              role: "admin",
              disabled: false,
              must_change_password: false,
              online_modes: false,
              email_verified: true,
              apple_linked: false,
            },
            {
              id: "11111111-1111-4111-8111-111111111103",
              email: "member@example.com",
              name: "Member Example",
              role: "member",
              disabled: false,
              must_change_password: true,
              online_modes: true,
              email_verified: true,
              apple_linked: true,
            },
          ],
          total: 2,
        });
      }
      return route.fallback();
    });

    await page.addInitScript(() => {
      localStorage.setItem("cs-theme", "dark");
      document.documentElement.dataset.theme = "dark";
    });

    for (const width of [1440, 390] as const) {
      await page.setViewportSize({ width, height: width === 1440 ? 1000 : 844 });
      await page.context().clearCookies();
      await page.goto("/sign-in", { waitUntil: "domcontentloaded" });
      await expect(page.getByTestId("sign-in-form")).toBeVisible();
      await expect(page.getByTestId("apple-signin")).toBeVisible();
      await save(page, "sign-in", width);

      await asMember(page);
      list = "empty";
      await page.goto("/sessions", { waitUntil: "domcontentloaded" });
      await expect(page.getByTestId("empty-sessions")).toBeVisible();
      await save(page, "dashboard-empty", width);

      list = "filled";
      await page.goto(`/sessions/${SESSION_ID}`, { waitUntil: "domcontentloaded" });
      await expect(page.getByTestId("report")).toBeVisible({ timeout: 15_000 });
      await save(page, "session", width);

      await page.getByRole("tab", { name: /transcript/i }).click();
      await expect(page.getByRole("button", { name: "hello" })).toBeVisible();
      await save(page, "transcript", width);

      await page.goto("/settings", { waitUntil: "domcontentloaded" });
      await expect(page.getByRole("heading", { name: /settings/i })).toBeVisible();
      await expect(page.getByTestId("account-rights-panel")).toBeVisible();
      await expect(page.getByTestId("consent-video_analysis").getByText("What is measured")).toBeVisible();
      await save(page, "settings", width);

      await asAdmin(page);
      await page.goto("/admin/users", { waitUntil: "domcontentloaded" });
      await expect(page.getByTestId("admin-users")).toBeVisible();
      await expect(page.getByTestId("admin-user").first()).toBeVisible();
      await save(page, "admin", width);
    }

    await asMember(page);
    list = "empty";
    for (const path of ["/sign-in", "/sessions", `/sessions/${SESSION_ID}`, "/settings"]) {
      await page.setViewportSize({ width: 320, height: 700 });
      if (path === "/sign-in") await page.context().clearCookies();
      else await asMember(page);
      await page.goto(path, { waitUntil: "domcontentloaded" });
      if (path.includes(SESSION_ID)) {
        await expect(page.getByTestId("report")).toBeVisible({ timeout: 15_000 });
        await page.getByRole("tab", { name: /transcript/i }).click();
      }
      const scrollWidth = await page.evaluate(() => document.documentElement.scrollWidth);
      expect(scrollWidth, path).toBeLessThanOrEqual(320);
    }
  });
});

function row(id: string, title: string, status: string, context: string, created: string, overall: number) {
  return { id, title, status, context_type: context, language: "en", created_at: created, overall };
}

function readySession() {
  return {
    id: SESSION_ID,
    title: "Quarterly product update",
    status: "ready",
    context_type: "exec_briefing",
    language: "en",
    slot_min: 12,
    created_at: "2026-11-12T15:00:00Z",
    media: { duration_s: 480 },
    job: {
      status: "succeeded",
      error: null,
      created_at: "2026-11-12T15:00:00Z",
      steps: ["ingest", "asr", "audio_features", "fusion_scoring", "report"].map((stage) => ({
        stage,
        status: "succeeded",
      })),
    },
  };
}

function json(route: import("@playwright/test").Route, body: unknown) {
  return route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(body) });
}

async function asMember(page: Page) {
  await page.context().clearCookies();
  await page.context().addCookies([
    await sessionCookie({
      email: "ci@example.invalid",
      role: "member",
      mustChangePassword: false,
    }),
  ]);
}

async function asAdmin(page: Page) {
  await page.context().clearCookies();
  await page.context().addCookies([
    await sessionCookie({
      email: "admin@example.com",
      role: "admin",
      mustChangePassword: false,
      id: "11111111-1111-4111-8111-111111111102",
    }),
  ]);
}

async function save(page: Page, name: string, width: number) {
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  expect(overflow, name).toBeLessThanOrEqual(1);
  await page.screenshot({ path: `${OUT}/${name}-${width}.png`, fullPage: true });
}
