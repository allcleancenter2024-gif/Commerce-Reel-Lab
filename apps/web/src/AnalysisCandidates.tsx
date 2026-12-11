import type { PanelProps } from "./Workspace";

type Result = {
  asset_id: string;
  silence: { start_ms: number; end_ms: number }[];
  scene_cuts_ms: number[];
};

export function AnalysisCandidates({ api, data, busy, mutate }: PanelProps) {
  return (
    <section aria-label="편집 후보">
      {data.jobs
        .filter(
          (job) =>
            job.kind === "media_analysis" &&
            job.status === "succeeded" &&
            job.revision === data.project.revision,
        )
        .map((job) => {
          const result = job.result as unknown as Result;
          const asset = data.assets.find(
            (asset) => asset.id === result.asset_id,
          );
          return (
            <form
              key={job.id}
              onSubmit={(event) => {
                event.preventDefault();
                const indices = new FormData(event.currentTarget)
                  .getAll("candidate")
                  .map(Number);
                if (!indices.length) return;
                void mutate(() =>
                  api.json(
                    "/projects/" +
                      data.project.id +
                      "/analysis/" +
                      job.id +
                      "/apply-silence",
                    "POST",
                    {
                      expected_revision: data.project.revision,
                      indices,
                    },
                  ),
                );
              }}
            >
              <h3>{asset?.source ?? "원본"} 편집 후보</h3>
              <p>
                원본 기준 시간입니다. 직접 듣고 선택하세요. 삭제 후에는 길이를
                다시 맞추고 승인해야 합니다.
              </p>
              {result.silence.map((item, index) => (
                <label className="check-label" key={index}>
                  <input
                    type="checkbox"
                    name="candidate"
                    value={index}
                    disabled={busy || asset?.rights_status !== "approved"}
                  />
                  무음 {(item.start_ms / 1000).toFixed(3)}~
                  {(item.end_ms / 1000).toFixed(3)}초
                </label>
              ))}
              {!result.silence.length && <p>무음 후보가 없습니다.</p>}
              <p>
                장면 전환 후보:{" "}
                {result.scene_cuts_ms.length
                  ? result.scene_cuts_ms
                      .map((ms) => (ms / 1000).toFixed(3) + "초")
                      .join(", ")
                  : "없음"}
              </p>
              <button
                disabled={
                  busy ||
                  !result.silence.length ||
                  asset?.rights_status !== "approved"
                }
              >
                선택한 무음 구간 삭제
              </button>
            </form>
          );
        })}
    </section>
  );
}
