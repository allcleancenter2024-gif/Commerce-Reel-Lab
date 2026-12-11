import { test, expect } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";
import { mkdir } from "node:fs/promises";
import path from "node:path";
import { pathToFileURL } from "node:url";

for (const width of [360, 768, 1440]) {
  test("단계 보고서 " + width + "px", async ({ page }) => {
    const errors: string[] = [];
    const external: string[] = [];
    page.on("pageerror", (error) => errors.push(error.message));
    page.on("request", (request) => {
      if (/^https?:/.test(request.url())) external.push(request.url());
    });
    await page.setViewportSize({ width, height: 1000 });
    await page.goto(pathToFileURL(path.resolve("docs/stages/index.html")).href);
    await expect(
      page.getByRole("heading", { name: "제작 도구의 진행 기록" }),
    ).toBeVisible();
    expect(await page.locator(".stage-row").count()).toBeGreaterThanOrEqual(5);
    await page.getByLabel("상태 보기").selectOption("blocked");
    await expect(page.locator(".stage-row:visible")).toHaveCount(1);
    await expect(
      page.getByRole("heading", { name: "실제 공급자 G0 검증" }),
    ).toBeVisible();
    await page.getByLabel("상태 보기").selectOption("all");
    const status = page.getByLabel("상태 보기");
    await status.focus();
    await expect(status).toBeFocused();
    expect(
      (
        await new AxeBuilder({ page })
          .withTags(["wcag2a", "wcag2aa", "wcag21aa"])
          .analyze()
      ).violations,
    ).toEqual([]);
    expect(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
    ).toBe(true);
    await mkdir(".local/stage-screenshots", { recursive: true });
    await page.screenshot({
      path: ".local/stage-screenshots/index-" + width + ".png",
      fullPage: true,
    });
    await page
      .getByRole("heading", { name: "단계별 보고서·반응형 대시보드" })
      .getByRole("link")
      .click();
    await expect(
      page.getByRole("heading", {
        level: 1,
        name: "단계별 보고서·반응형 대시보드",
      }),
    ).toBeVisible();
    await expect(
      page.getByRole("link", { name: "Markdown 보고서" }),
    ).toHaveAttribute("href", "s04-stage-reporting.md");
    expect(
      (
        await new AxeBuilder({ page })
          .withTags(["wcag2a", "wcag2aa", "wcag21aa"])
          .analyze()
      ).violations,
    ).toEqual([]);
    expect(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
    ).toBe(true);
    await page.screenshot({
      path: ".local/stage-screenshots/report-" + width + ".png",
      fullPage: true,
    });
    expect(errors).toEqual([]);
    expect(external).toEqual([]);
  });
}
