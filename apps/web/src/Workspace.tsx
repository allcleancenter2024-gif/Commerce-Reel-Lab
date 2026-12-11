import { useCallback, useEffect, useState } from "react";
import type {
  Api,
  ProjectRead,
  WorkspaceData,
  JobRead,
  CostSummary,
} from "./api";
import { explain } from "./api";
import { EditorPanel } from "./EditorPanel";
import { ReviewPanel } from "./ReviewPanel";
import { Status } from "./components";
import { AssetsPanel, EvidencePanel, JobsPanel } from "./panels";

export type Mutate = (
  work: () => Promise<unknown>,
  after?: () => void,
) => Promise<void>;
export interface PanelProps {
  api: Api;
  data: WorkspaceData;
  busy: boolean;
  mutate: Mutate;
}

export function Workspace({
  api,
  id,
  onUpdated,
}: {
  api: Api;
  id: string;
  onUpdated: (project: ProjectRead) => void;
}) {
  const [data, setData] = useState<WorkspaceData | null>(null);
  const [tab, setTab] = useState("evidence");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const refresh = useCallback(
    async (signal?: AbortSignal) => {
      const fresh = await api.workspace(id, signal);
      setData(fresh);
      onUpdated(fresh.project);
    },
    [api, id, onUpdated],
  );
  useEffect(() => {
    const controller = new AbortController();
    refresh(controller.signal).catch((error) => {
      if (!controller.signal.aborted) setError(explain(error));
    });
    return () => controller.abort();
  }, [refresh]);
  const active =
    data?.jobs.some((job) =>
      ["queued", "submitting", "submitted", "running"].includes(job.status),
    ) ?? false;
  useEffect(() => {
    if (!active) return;
    const controller = new AbortController();
    let inFlight = false;
    const timer = window.setInterval(async () => {
      if (inFlight) return;
      inFlight = true;
      try {
        const [project, jobs, costs] = await Promise.all([
          api.json<ProjectRead>(
            "/projects/" + id,
            "GET",
            undefined,
            controller.signal,
          ),
          api.json<JobRead[]>(
            "/projects/" + id + "/jobs",
            "GET",
            undefined,
            controller.signal,
          ),
          api.json<CostSummary>(
            "/projects/" + id + "/costs",
            "GET",
            undefined,
            controller.signal,
          ),
        ]);
        if (!controller.signal.aborted)
          setData((previous) =>
            previous ? { ...previous, jobs, costs, project } : previous,
          );
      } catch (error) {
        if (!controller.signal.aborted) setError(explain(error));
      } finally {
        inFlight = false;
      }
    }, 1200);
    return () => {
      controller.abort();
      window.clearInterval(timer);
    };
  }, [active, api, id]);
  const mutate: Mutate = async (work, after) => {
    setBusy(true);
    setError("");
    try {
      await work();
      await refresh();
      after?.();
    } catch (error) {
      setError(explain(error));
      await refresh().catch(() => undefined);
    } finally {
      setBusy(false);
    }
  };
  if (!data)
    return (
      <section className="workspace-loading" aria-live="polite">
        <h1>프로젝트 불러오기</h1>
        {error ? (
          <p role="alert" className="error">
            {error}
          </p>
        ) : (
          <p>자료와 변경 내용을 확인하고 있습니다.</p>
        )}
        <button onClick={() => void mutate(async () => undefined)}>
          다시 불러오기
        </button>
      </section>
    );
  const props = { api, data, busy, mutate };
  return (
    <div className="workspace">
      <div className="workspace-heading">
        <div>
          <div className="heading-meta">
            <span>
              프로젝트 <code>{id.slice(0, 8)}</code>
            </span>
            <Status status={data.project.status} />
          </div>
          <h1>{data.project.target_duration_ms / 1000}초 상품 영상</h1>
          <p className="muted">
            현재 변경 버전 {data.project.revision} · 상품 근거와 원본 자료를
            먼저 확인하세요.
          </p>
        </div>
        <button
          disabled={busy}
          onClick={() => void mutate(async () => undefined)}
        >
          새로고침
        </button>
      </div>
      <ol className="workflow" aria-label="제작 단계">
        <li className={["evidence", "assets"].includes(tab) ? "current" : ""}>
          상품과 자료 확인
        </li>
        <li className={tab === "editor" ? "current" : ""}>대본·편집</li>
        <li className={tab === "review" ? "current" : ""}>검수·내보내기</li>
      </ol>
      <nav className="workspace-tabs" aria-label="작업 내용">
        {[
          ["evidence", "상품과 근거"],
          ["assets", "원본 자료"],
          ["editor", "대본·편집"],
          ["review", "검수·내보내기"],
          ["jobs", "작업과 비용"],
        ].map(([value, text]) => (
          <button
            key={value}
            aria-pressed={tab === value}
            onClick={() => setTab(value)}
          >
            {text}
            <span>
              {value === "evidence"
                ? data.claims.length
                : value === "assets"
                  ? data.assets.length
                  : value === "jobs"
                    ? data.jobs.length
                    : ""}
            </span>
          </button>
        ))}
      </nav>
      {error && (
        <div className="error workspace-error" role="alert">
          {error}
          <button
            className="text-button"
            onClick={() => setError("")}
            aria-label="알림 닫기"
          >
            닫기
          </button>
        </div>
      )}
      {busy && (
        <p className="saving" role="status">
          변경 내용을 저장하고 있습니다…
        </p>
      )}
      <section hidden={tab !== "editor"}>
        <EditorPanel {...props} />
      </section>
      {tab === "evidence" ? (
        <EvidencePanel {...props} />
      ) : tab === "assets" ? (
        <AssetsPanel {...props} />
      ) : tab === "editor" ? null : tab === "review" ? (
        <ReviewPanel {...props} />
      ) : (
        <JobsPanel {...props} />
      )}
    </div>
  );
}
