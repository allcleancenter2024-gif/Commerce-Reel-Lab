import { useEffect, useState } from "react";
import type { PanelProps } from "./Workspace";
import { explain } from "./api";
import type { ApprovalRequest } from "../../../packages/contracts/generated/ApprovalRequest";

type Stage = ApprovalRequest["stage"];
interface Approval {
  stage: Stage;
  revision: number;
  job_id: string | null;
}
interface Render {
  job_id: string;
  revision: number;
  current: boolean;
  qa: {
    passed: boolean;
    warnings: string[];
    integrated_lufs: number | null;
    true_peak_dbtp: number | null;
    checks: Record<string, boolean>;
  };
}
const stages: { stage: Stage; title: string; checks: [string, string][] }[] = [
  {
    stage: "facts_verified",
    title: "1. 상품 근거와 권리 확인",
    checks: [
      ["sources_checked", "원본 출처를 확인했습니다"],
      ["rights_checked", "모든 자료의 이용 권리를 확인했습니다"],
      ["claims_checked", "대본과 자막의 주장에 근거가 있습니다"],
    ],
  },
  {
    stage: "storyboard_approved",
    title: "2. 대본과 타임라인 승인",
    checks: [
      ["script_checked", "대본과 장면의 내용이 적절합니다"],
      ["timing_checked", "전체 길이와 장면 순서를 확인했습니다"],
    ],
  },
  {
    stage: "qa_passed",
    title: "3. 렌더 결과 검수",
    checks: [
      ["product_fidelity", "상품 형태·색상·표현을 확인했습니다"],
      ["claims_verified", "최종 영상의 주장과 근거가 일치합니다"],
      ["rights_verified", "최종 자료의 권리를 확인했습니다"],
      ["ai_disclosure", "AI 사용 표시의 필요성과 반영을 확인했습니다"],
      ["captions_reviewed", "자막의 문구·타이밍·잘림을 확인했습니다"],
      ["audio_reviewed", "음성·음량·무음 경고를 확인했습니다"],
    ],
  },
  {
    stage: "export_approved",
    title: "4. 최종 내보내기 승인",
    checks: [
      ["final_reviewed", "선택한 최종 영상을 확인했습니다"],
      ["manual_publish_only", "다운로드 후 직접 게시하겠습니다"],
    ],
  },
];

export function ReviewPanel({ api, data, busy, mutate }: PanelProps) {
  const base = "/projects/" + data.project.id;
  const [approvals, setApprovals] = useState<Approval[]>([]);
  const [renders, setRenders] = useState<Render[]>([]);
  const [selected, setSelected] = useState("");
  const [checks, setChecks] = useState<Record<string, boolean>>({});
  const [preview, setPreview] = useState("");
  const [error, setError] = useState("");
  const [exportId, setExportId] = useState("");
  useEffect(() => {
    const controller = new AbortController();
    Promise.all([
      api.json<Approval[]>(
        base + "/approvals",
        "GET",
        undefined,
        controller.signal,
      ),
      api.json<Render[]>(
        base + "/renders",
        "GET",
        undefined,
        controller.signal,
      ),
    ])
      .then(([a, r]) => {
        setApprovals(a);
        setRenders(r);
      })
      .catch((e) => {
        if (!controller.signal.aborted) setError(explain(e));
      });
    return () => controller.abort();
  }, [api, base, data.project.revision, data.project.status, data.jobs]);
  useEffect(() => {
    setChecks({});
    setExportId("");
  }, [data.project.revision, selected]);
  const render = renders.find(
    (item) => item.job_id === selected && item.current,
  );
  useEffect(() => {
    setPreview("");
    if (!render) return;
    const controller = new AbortController();
    let url = "";
    api
      .blob(base + "/renders/" + render.job_id + "/preview", controller.signal)
      .then((blob) => {
        if (!controller.signal.aborted) {
          url = URL.createObjectURL(blob);
          setPreview(url);
        }
      })
      .catch((e) => {
        if (!controller.signal.aborted) setError(explain(e));
      });
    return () => {
      controller.abort();
      if (url) URL.revokeObjectURL(url);
    };
  }, [api, base, render]);
  const approved = (stage: Stage) =>
    approvals.some(
      (item) =>
        item.stage === stage &&
        (stage === "facts_verified" ||
          stage === "storyboard_approved" ||
          item.job_id === selected),
    );
  async function download(format: string) {
    setError("");
    try {
      const blob = await api.blob(
        base + "/exports/" + exportId + "?format=" + format,
      );
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = "commerce-reel." + format;
      document.body.append(anchor);
      anchor.click();
      anchor.remove();
      window.setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (e) {
      setError(explain(e));
    }
  }
  return (
    <div className="review-panel">
      <div className="panel-intro">
        <div>
          <span className="eyebrow">REVIEW & EXPORT</span>
          <h2>확인한 버전만 내보내기</h2>
          <p>
            수정하면 기존 승인은 해제됩니다. 각 항목은 최종 결과를 직접 확인한
            뒤 표시하세요.
          </p>
        </div>
        <span className="badge">현재 v{data.project.revision}</span>
      </div>
      {error && (
        <p role="alert" className="error">
          {error}
        </p>
      )}
      <div className="approval-grid">
        {stages.slice(0, 2).map((item) => gate(item))}
      </div>
      <section className="render-section">
        <div className="section-heading">
          <h2>로컬 영상 만들기</h2>
          <span>1080 × 1920 · 30fps · CPU</span>
        </div>
        <p>
          외부 생성 비용 없이 승인된 자료를 합성합니다. 입력한 내레이션은
          자동으로 음성 변환되지 않습니다.
        </p>
        <button
          className="primary"
          disabled={
            busy ||
            !approved("facts_verified") ||
            !approved("storyboard_approved") ||
            data.jobs.some(
              (job) =>
                job.kind === "render" &&
                ["queued", "submitting", "running"].includes(job.status),
            )
          }
          onClick={() =>
            void mutate(() =>
              api.json(base + "/jobs", "POST", {
                expected_revision: data.project.revision,
                kind: "render",
                provider: "local",
                request_key: crypto.randomUUID(),
              }),
            )
          }
        >
          로컬 렌더 시작
        </button>
        <label>
          검수할 렌더
          <select
            value={selected}
            onChange={(e) => setSelected(e.target.value)}
          >
            <option value="">현재 버전의 렌더 선택</option>
            {renders
              .filter((item) => item.current)
              .map((item) => (
                <option key={item.job_id} value={item.job_id}>
                  v{item.revision} · {item.job_id.slice(0, 8)} ·{" "}
                  {item.qa.passed ? "형식 검사 통과" : "형식 검사 실패"}
                </option>
              ))}
          </select>
        </label>
        {render && (
          <div className="render-review">
            {preview ? (
              <video controls src={preview} aria-label="검수용 영상" />
            ) : (
              <p>검수용 영상 불러오는 중…</p>
            )}
            <div>
              <h3>기술 검사</h3>
              <p>
                형식 검사{" "}
                {Object.values(render.qa.checks).filter(Boolean).length} /{" "}
                {Object.keys(render.qa.checks).length} 통과
              </p>
              <p>
                통합 음량 {render.qa.integrated_lufs ?? "측정 불가 (무음)"} LUFS
                <br />
                최대 피크 {render.qa.true_peak_dbtp ?? "측정 불가"} dBTP
              </p>
              {render.qa.warnings.length > 0 && (
                <p className="warning">
                  음량 경고가 있습니다. 무음 의도와 음원을 직접 확인해 주세요.
                </p>
              )}
              <p className="muted">
                미리보기는 270 × 480 검수용입니다. 상품 정확성·자막·음성은 직접
                검수해야 합니다.
              </p>
            </div>
          </div>
        )}
      </section>
      <div className="approval-grid">
        {stages.slice(2).map((item) => gate(item))}
      </div>
      <section className="export-section">
        <h2>승인된 파일 내려받기</h2>
        <p>최종 MP4, 자막 SRT, 내레이션 TXT를 제공합니다.</p>
        <button
          disabled={
            busy ||
            !render ||
            !approved("qa_passed") ||
            !approved("export_approved")
          }
          onClick={() =>
            void mutate(async () => {
              const value = await api.json<{ id: string }>(
                base + "/exports",
                "POST",
                {
                  expected_revision: data.project.revision,
                  job_id: selected,
                },
              );
              setExportId(value.id);
            })
          }
        >
          내보내기 준비
        </button>
        {exportId && (
          <div className="actions">
            {["mp4", "srt", "txt"].map((format) => (
              <button key={format} onClick={() => void download(format)}>
                {format.toUpperCase()} 다운로드
              </button>
            ))}
          </div>
        )}
      </section>
    </div>
  );
  function gate(item: (typeof stages)[number]) {
    const complete = approved(item.stage);
    const needsRender = ["qa_passed", "export_approved"].includes(item.stage);
    return (
      <form
        className="approval-card"
        key={item.stage}
        onSubmit={(e) => {
          e.preventDefault();
          void mutate(() =>
            api.json(base + "/approve", "POST", {
              expected_revision: data.project.revision,
              stage: item.stage,
              checks: Object.fromEntries(
                item.checks.map(([key]) => [key, checks[key] === true]),
              ),
              ...(needsRender ? { job_id: selected } : {}),
            }),
          );
        }}
      >
        <h3>{item.title}</h3>
        <p className={complete ? "approved-label" : "muted"}>
          {complete ? "현재 버전 승인됨" : "직접 확인 필요"}
        </p>
        {item.checks.map(([key, label]) => (
          <label className="check-label" key={key}>
            <input
              type="checkbox"
              required
              checked={checks[key] ?? false}
              onChange={(e) =>
                setChecks((previous) => ({
                  ...previous,
                  [key]: e.target.checked,
                }))
              }
            />
            {label}
          </label>
        ))}
        <button
          disabled={
            busy ||
            complete ||
            (needsRender && !render) ||
            !item.checks.every(([key]) => checks[key])
          }
        >
          {complete ? "승인 완료" : "확인하고 승인"}
        </button>
      </form>
    );
  }
}
