import { test, expect } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";
import { mkdir } from "node:fs/promises";
import path from "node:path";

for (const width of [360, 768, 1440]) {
  test("상품·근거·권리·작업 흐름 " + width + "px", async ({ page }) => {
    test.skip(
      !process.env.E2E_KEY_FILE || !process.env.E2E_MEDIA_FILE,
      "Run via scripts/run_e2e.py",
    );
    test.setTimeout(150000);
    const errors: string[] = [];
    page.on("pageerror", (error) => errors.push(error.message));
    await page.setViewportSize({ width, height: 1000 });
    await page.goto("/");
    await expect(
      page.getByRole("heading", { name: "작업실 연결" }),
    ).toBeVisible();
    await page
      .getByLabel("키 파일 불러오기")
      .setInputFiles(process.env.E2E_KEY_FILE!);
    await page
      .getByRole("button", { name: "작업실 연결", exact: true })
      .click();
    await page
      .getByRole("button", { name: "＋ 새 프로젝트", exact: true })
      .click();
    await expect(page.getByRole("dialog")).toBeVisible();
    await page
      .getByRole("dialog")
      .getByRole("button", { name: "프로젝트 만들기", exact: true })
      .click();
    await expect(page.getByRole("dialog")).toBeHidden();
    await expect(
      page.getByRole("heading", { name: "15초 상품 영상" }),
    ).toBeVisible();
    await page.getByLabel("상품 코드 (SKU)").fill("BOTTLE-001");
    await page
      .getByLabel("상품 정보", { exact: true })
      .fill("용량 500mL, 스테인리스 소재");
    await page.getByLabel("정보 출처").fill("테스트용 제품 명세");
    await page.getByRole("button", { name: "상품 등록", exact: true }).click();
    await expect(
      page.getByRole("heading", { name: "BOTTLE-001" }),
    ).toBeVisible();
    await page.getByLabel("대상 상품").selectOption({ label: "BOTTLE-001" });
    await page.getByLabel("영상에 사용할 내용").fill("용량은 500mL입니다");
    await page.getByLabel("확인 근거").fill("제품 명세 1절");
    await page.getByRole("button", { name: "검토 대기로 추가" }).click();
    await expect(
      page.getByRole("heading", { name: "용량은 500mL입니다" }),
    ).toBeVisible();
    await page.getByRole("button", { name: "근거 검토", exact: true }).click();
    await page
      .getByLabel("검토 내용", { exact: true })
      .fill("테스트 명세의 용량을 확인했습니다.");
    await page.getByRole("button", { name: "확인하고 승인" }).click();
    await expect(page.getByRole("dialog")).toBeHidden();
    await expect(page.getByText("승인됨", { exact: true })).toBeVisible();
    const evidenceA11y = await new AxeBuilder({ page })
      .withTags(["wcag2a", "wcag2aa", "wcag21aa"])
      .analyze();
    expect(evidenceA11y.violations).toEqual([]);
    await page.getByRole("button", { name: /원본 자료/ }).click();
    await page
      .getByLabel("원본 파일", { exact: true })
      .setInputFiles(process.env.E2E_MEDIA_FILE!);
    await page.getByLabel("자료 출처").fill("직접 생성한 무음 1초");
    await page
      .getByLabel("이용 권리 근거")
      .fill("테스트를 위해 직접 생성한 합성 음성 자료");
    await page
      .getByRole("button", { name: "자료 올리기", exact: true })
      .click();
    await expect(
      page.getByRole("heading", { name: "직접 생성한 무음 1초" }),
    ).toBeVisible();
    await expect(
      page.getByRole("button", { name: "미리보기", exact: true }),
    ).toBeDisabled();
    await page
      .getByRole("button", { name: "이용 권리 검토", exact: true })
      .click();
    await page
      .getByLabel("검토 내용", { exact: true })
      .fill("합성 무음 파일의 자체 제작 권리를 확인했습니다.");
    await page.getByRole("button", { name: "확인하고 승인" }).click();
    await expect(page.getByRole("dialog")).toBeHidden();
    await page.getByRole("button", { name: "미리보기", exact: true }).click();
    await expect(page.getByRole("dialog")).toBeVisible();
    await page.keyboard.press("Escape");
    await expect(page.getByRole("dialog")).toBeHidden();
    await expect(
      page.getByRole("button", { name: "미리보기", exact: true }),
    ).toBeFocused();
    await page
      .getByRole("button", { name: "무음·장면 후보 분석", exact: true })
      .click();
    await expect(
      page.getByRole("heading", { name: "직접 생성한 무음 1초 편집 후보" }),
    ).toBeVisible({ timeout: 30000 });
    await expect(page.getByLabel("무음 0.000~1.000초")).toBeVisible();
    await page.getByRole("button", { name: "미리보기", exact: true }).click();
    await expect(page.getByRole("dialog")).toBeVisible();
    await page.keyboard.press("Escape");
    await expect(page.getByRole("dialog")).toBeHidden();
    await page.screenshot({
      path: ".local/analysis-" + width + ".png",
      fullPage: true,
    });
    const assetsA11y = await new AxeBuilder({ page })
      .withTags(["wcag2a", "wcag2aa", "wcag21aa"])
      .analyze();
    expect(assetsA11y.violations).toEqual([]);

    await page
      .getByLabel("원본 파일", { exact: true })
      .setInputFiles(process.env.E2E_IMAGE_FILE!);
    await page.getByLabel("자료 출처").fill("합성 검수 이미지");
    await page
      .getByLabel("이용 권리 근거")
      .fill("테스트에서 직접 생성한 이미지");
    await page
      .getByRole("button", { name: "자료 올리기", exact: true })
      .click();
    const imageCard = page.locator("article").filter({
      has: page.getByRole("heading", {
        name: "합성 검수 이미지",
        exact: true,
      }),
    });
    await imageCard
      .getByRole("button", { name: "이용 권리 검토", exact: true })
      .click();
    await page
      .getByLabel("검토 내용", { exact: true })
      .fill("합성 이미지의 테스트 사용 권리 확인");
    await page
      .getByRole("button", { name: "확인하고 승인", exact: true })
      .click();
    await expect(page.getByRole("dialog")).toBeHidden();
    await page.getByRole("button", { name: "대본·편집", exact: true }).click();
    await page
      .getByRole("button", { name: "빈 씬 구성 만들기", exact: true })
      .click();
    await expect(
      page.getByRole("group", { name: "씬 1", exact: true }),
    ).toBeVisible();
    for (const index of [1, 2, 3]) {
      const scene = page.getByRole("group", {
        name: "씬 " + index,
        exact: true,
      });
      await scene
        .getByRole("textbox", { name: "내레이션", exact: true })
        .fill("용량은 500mL입니다");
      if (index === 1) {
        await page
          .getByRole("button", { name: "검수·내보내기", exact: true })
          .click();
        await page
          .getByRole("button", { name: "대본·편집", exact: true })
          .click();
        await expect(
          scene.getByRole("textbox", { name: "내레이션", exact: true }),
        ).toHaveValue("용량은 500mL입니다");
      }
      await scene
        .getByRole("combobox", { name: "화면 원본", exact: true })
        .selectOption({ index: 1 });
      await scene.getByLabel("용량은 500mL입니다", { exact: true }).check();
    }
    await page
      .getByRole("button", {
        name: "씬 대본으로 자막 다시 만들기",
        exact: true,
      })
      .click();
    for (const index of [1, 2, 3]) {
      await page
        .getByRole("group", { name: "자막 " + index, exact: true })
        .getByLabel("자막 검토 완료")
        .check();
    }
    await page
      .getByRole("button", { name: "편집 내용 저장", exact: true })
      .click();
    await expect(
      page.getByRole("button", {
        name: "씬으로 타임라인 다시 만들기",
        exact: true,
      }),
    ).toBeEnabled();
    await page
      .getByRole("button", { name: "씬으로 타임라인 다시 만들기", exact: true })
      .click();
    await expect(page.getByRole("group", { name: /video/ })).toHaveCount(3);
    await page.getByRole("button", { name: "되돌리기", exact: true }).click();
    await expect(page.getByRole("group", { name: /video/ })).toHaveCount(0);
    await page.getByRole("button", { name: "다시 실행", exact: true }).click();
    await expect(page.getByRole("group", { name: /video/ })).toHaveCount(3);
    const editorAccessibility = await new AxeBuilder({ page })
      .withTags(["wcag2a", "wcag2aa", "wcag21aa"])
      .analyze();
    expect(editorAccessibility.violations).toEqual([]);
    await page.screenshot({
      path: path.resolve(
        "docs/qa/reports/screenshots/EDITOR-" + width + ".png",
      ),
      fullPage: true,
    });
    await page
      .getByRole("button", { name: "검수·내보내기", exact: true })
      .click();
    for (const title of [
      "1. 상품 근거와 권리 확인",
      "2. 대본과 타임라인 승인",
    ]) {
      const card = page.locator("form").filter({
        has: page.getByRole("heading", { name: title, exact: true }),
      });
      for (const check of await card.getByRole("checkbox").all())
        await check.check();
      await card
        .getByRole("button", { name: "확인하고 승인", exact: true })
        .click();
      await expect(
        card.getByRole("button", { name: "승인 완료", exact: true }),
      ).toBeVisible();
    }
    await page
      .getByRole("button", { name: "로컬 렌더 시작", exact: true })
      .click();
    await expect(
      page
        .getByRole("combobox", { name: "검수할 렌더", exact: true })
        .locator("option"),
    ).toHaveCount(2, { timeout: 90000 });
    const choice = await page
      .getByLabel("검수할 렌더")
      .locator("option")
      .nth(1)
      .getAttribute("value");
    await page
      .getByRole("combobox", { name: "검수할 렌더", exact: true })
      .selectOption(choice!);
    await expect(page.getByLabel("검수용 영상", { exact: true })).toBeVisible();
    for (const title of ["3. 렌더 결과 검수", "4. 최종 내보내기 승인"]) {
      const card = page.locator("form").filter({
        has: page.getByRole("heading", { name: title, exact: true }),
      });
      for (const check of await card.getByRole("checkbox").all())
        await check.check();
      await card
        .getByRole("button", { name: "확인하고 승인", exact: true })
        .click();
      await expect(
        card.getByRole("button", { name: "승인 완료", exact: true }),
      ).toBeVisible();
    }
    await page
      .getByRole("button", { name: "내보내기 준비", exact: true })
      .click();
    for (const format of ["MP4", "SRT", "TXT"]) {
      const download = page.waitForEvent("download");
      await page
        .getByRole("button", { name: format + " 다운로드", exact: true })
        .click();
      expect((await download).suggestedFilename()).toBe(
        "commerce-reel." + format.toLowerCase(),
      );
    }
    const reviewAccessibility = await new AxeBuilder({ page })
      .withTags(["wcag2a", "wcag2aa", "wcag21aa"])
      .analyze();
    expect(reviewAccessibility.violations).toEqual([]);
    expect(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= window.innerWidth,
      ),
    ).toBeTruthy();
    await page.screenshot({
      path: path.resolve(
        "docs/qa/reports/screenshots/REVIEW-" + width + ".png",
      ),
      fullPage: true,
    });

    await page.getByRole("button", { name: /작업과 비용/ }).click();
    await page.getByRole("button", { name: "연결 상태 점검" }).click();
    await expect(page.getByText("점검 완료", { exact: true })).toBeVisible();
    await page.getByLabel("점검 상황").selectOption("response_lost");
    await page.getByRole("button", { name: "연결 상태 점검" }).click();
    await expect(
      page.getByText("결과 확인 필요", { exact: true }),
    ).toBeVisible();
    await expect(
      page.getByRole("button", { name: "연결 상태 점검" }),
    ).toBeDisabled();
    await page.getByRole("button", { name: "점검 결과 기록" }).click();
    await page.getByLabel("확정할 모의 비용").fill("0");
    await page.getByLabel("확인 근거").fill("모의 작업 결과 확인");
    await page.getByLabel("정리 사유").fill("모의 제출 실패로 비용 없음");
    await page.getByRole("button", { name: "결과 기록", exact: true }).click();
    await expect(page.getByRole("dialog")).toBeHidden();
    await expect(
      page.getByRole("button", { name: "연결 상태 점검" }),
    ).toBeEnabled();
    await expect(page.getByText("실패", { exact: true })).toBeVisible();
    expect(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= window.innerWidth,
      ),
    ).toBeTruthy();
    const accessibility = await new AxeBuilder({ page })
      .withTags(["wcag2a", "wcag2aa", "wcag21aa"])
      .analyze();
    expect(accessibility.violations).toEqual([]);
    await mkdir(path.resolve("docs/qa/reports/screenshots"), {
      recursive: true,
    });
    await page.screenshot({
      path: path.resolve(
        "docs/qa/reports/screenshots/WORKSPACE-" + width + ".png",
      ),
      fullPage: true,
    });
    await page.getByRole("button", { name: /상품과 근거/ }).click();
    await page.screenshot({
      path: path.resolve(
        "docs/qa/reports/screenshots/EVIDENCE-" + width + ".png",
      ),
      fullPage: true,
    });
    expect(
      await page.evaluate(() => [localStorage.length, sessionStorage.length]),
    ).toEqual([0, 0]);
    await page.reload();
    await expect(
      page.getByRole("heading", { name: "작업실 연결" }),
    ).toBeVisible();
    expect(errors).toEqual([]);
  });
}
