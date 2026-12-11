import { useEffect, useRef, useState } from "react";
import type { FormEvent } from "react";
import type { AssetRead, ClaimRead, ProductRead, JobRead } from "./api";
import { explain, money } from "./api";
import { AnalysisCandidates } from "./AnalysisCandidates";
import { Modal, Status } from "./components";
import type { PanelProps } from "./Workspace";

type Review = {
  type: "asset" | "claim";
  id: string;
  status: "approved" | "revoked";
};

function ReviewModal({
  review,
  busy,
  onClose,
  onSave,
}: {
  review: Review;
  busy: boolean;
  onClose: () => void;
  onSave: (reason: string) => void;
}) {
  const [reason, setReason] = useState("");
  return (
    <Modal
      title={review.status === "approved" ? "검토 내용 승인" : "승인 철회"}
      onClose={onClose}
    >
      <form
        onSubmit={(event) => {
          event.preventDefault();
          onSave(reason);
        }}
      >
        <p>
          근거 또는 이용 권리를 직접 확인한 내용을 기록하세요. 이 작업은
          프로젝트의 변경 버전을 갱신합니다.
        </p>
        <label>
          검토 내용
          <textarea
            required
            minLength={1}
            maxLength={2000}
            value={reason}
            onChange={(event) => setReason(event.target.value)}
            placeholder="확인한 출처, 이용 범위 또는 철회 사유"
          />
        </label>
        <div className="actions">
          <button type="button" onClick={onClose}>
            취소
          </button>
          <button className="primary" disabled={busy || !reason.trim()}>
            {review.status === "approved" ? "확인하고 승인" : "철회 기록"}
          </button>
        </div>
      </form>
    </Modal>
  );
}

export function EvidencePanel({ api, data, busy, mutate }: PanelProps) {
  const [review, setReview] = useState<Review | null>(null);
  const productForm = useRef<HTMLFormElement>(null);
  const claimForm = useRef<HTMLFormElement>(null);
  const base = "/projects/" + data.project.id;
  function addProduct(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    void mutate(
      () =>
        api.json<ProductRead>(base + "/products", "POST", {
          expected_revision: data.project.revision,
          sku: form.get("sku"),
          specs: { description: form.get("description") },
          source_ref: form.get("source_ref"),
        }),
      () => productForm.current?.reset(),
    );
  }
  function addClaim(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    void mutate(
      () =>
        api.json<ClaimRead>(base + "/claims", "POST", {
          expected_revision: data.project.revision,
          product_id: form.get("product_id"),
          text: form.get("text"),
          evidence_ref: form.get("evidence_ref"),
        }),
      () => claimForm.current?.reset(),
    );
  }
  return (
    <div className="panel-layout">
      <div className="records">
        <section className="record-section">
          <div className="section-heading">
            <h2>상품 정보</h2>
            <span>{data.products.length}개 상품</span>
          </div>
          {data.products.length ? (
            data.products.map((product) => (
              <article className="product-record" key={product.id}>
                <span className="product-symbol" aria-hidden="true">
                  □
                </span>
                <div>
                  <h3>{product.sku}</h3>
                  <p>
                    {product.specs.description ||
                      Object.values(product.specs).join(", ")}
                  </p>
                  <p className="source">출처: {product.source_ref}</p>
                </div>
                <span className="tag">입력됨</span>
              </article>
            ))
          ) : (
            <div className="empty-inline">
              <h3>어떤 상품의 영상을 만드나요?</h3>
              <p>상품 코드와 주요 정보, 확인할 수 있는 출처를 입력하세요.</p>
            </div>
          )}
        </section>
        <section className="record-section">
          <div className="section-heading">
            <h2>영상에 사용할 주장</h2>
            <span>
              {data.claims.filter((item) => item.status === "approved").length}
              개 승인
            </span>
          </div>
          <p className="muted">
            가격·스펙·효능을 자동 승인하지 않습니다. 출처를 확인하고 직접
            검토하세요.
          </p>
          {data.claims.length ? (
            data.claims.map((claim) => (
              <article className="claim-record" key={claim.claim_id}>
                <div className="record-top">
                  <Status status={claim.status} />
                  <span>
                    {
                      data.products.find((item) => item.id === claim.product_id)
                        ?.sku
                    }
                  </span>
                </div>
                <h3>{claim.text}</h3>
                <p className="source">근거: {claim.evidence_ref}</p>
                <div className="record-actions">
                  <button
                    disabled={busy}
                    onClick={() =>
                      setReview({
                        type: "claim",
                        id: claim.claim_id,
                        status:
                          claim.status === "approved" ? "revoked" : "approved",
                      })
                    }
                  >
                    {claim.status === "approved" ? "승인 철회" : "근거 검토"}
                  </button>
                </div>
              </article>
            ))
          ) : (
            <p className="empty-note">
              등록된 주장이 없습니다. 상품을 등록한 뒤 근거와 함께 추가하세요.
            </p>
          )}
        </section>
      </div>
      <div className="entry-column">
        <section className="entry-box">
          <h2>상품 등록</h2>
          <form ref={productForm} onSubmit={addProduct}>
            <label>
              상품 코드 (SKU)
              <input
                name="sku"
                required
                maxLength={100}
                placeholder="예: BOTTLE-001"
              />
            </label>
            <label>
              상품 정보
              <textarea
                name="description"
                required
                maxLength={2000}
                placeholder="용량, 크기 등 확인 가능한 정보"
              />
            </label>
            <label>
              정보 출처
              <input
                name="source_ref"
                required
                maxLength={2000}
                placeholder="제조사 설명서 또는 자료 이름"
              />
            </label>
            <button className="primary" disabled={busy}>
              상품 등록
            </button>
          </form>
        </section>
        <section className="entry-box">
          <h2>주장 추가</h2>
          <form ref={claimForm} onSubmit={addClaim}>
            <label>
              대상 상품
              <select name="product_id" required defaultValue="">
                <option value="" disabled>
                  상품을 선택하세요
                </option>
                {data.products.map((product) => (
                  <option key={product.id} value={product.id}>
                    {product.sku}
                  </option>
                ))}
              </select>
            </label>
            <label>
              영상에 사용할 내용
              <textarea
                name="text"
                required
                maxLength={2000}
                placeholder="근거로 확인할 수 있는 내용"
              />
            </label>
            <label>
              확인 근거
              <input
                name="evidence_ref"
                required
                maxLength={2000}
                placeholder="문서 이름, 페이지 또는 출처"
              />
            </label>
            <button disabled={busy || !data.products.length}>
              검토 대기로 추가
            </button>
          </form>
        </section>
      </div>
      {review && (
        <ReviewModal
          review={review}
          busy={busy}
          onClose={() => setReview(null)}
          onSave={(reason) =>
            void mutate(
              () =>
                api.json(base + "/claims/" + review.id, "PATCH", {
                  expected_revision: data.project.revision,
                  status: review.status,
                  reason,
                }),
              () => setReview(null),
            )
          }
        />
      )}
    </div>
  );
}

export function AssetsPanel({ api, data, busy, mutate }: PanelProps) {
  const [review, setReview] = useState<Review | null>(null);
  const [preview, setPreview] = useState<{
    url: string;
    asset: AssetRead;
  } | null>(null);
  const [previewBusy, setPreviewBusy] = useState(false);
  const [previewError, setPreviewError] = useState("");
  const previewRequest = useRef<AbortController | null>(null);
  useEffect(() => () => previewRequest.current?.abort(), []);
  const formRef = useRef<HTMLFormElement>(null);
  const base = "/projects/" + data.project.id;
  useEffect(
    () => () => {
      if (preview) URL.revokeObjectURL(preview.url);
    },
    [preview],
  );
  function upload(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    form.set("expected_revision", String(data.project.revision));
    void mutate(
      () => api.json(base + "/assets", "POST", form),
      () => formRef.current?.reset(),
    );
  }
  function open(asset: AssetRead) {
    if (previewBusy) return;
    const controller = new AbortController();
    previewRequest.current?.abort();
    previewRequest.current = controller;
    setPreviewBusy(true);
    setPreviewError("");
    const analysis = data.jobs.find(
      (job) =>
        job.kind === "media_analysis" &&
        job.status === "succeeded" &&
        job.revision === data.project.revision &&
        (job.result as { asset_id?: string } | null)?.asset_id === asset.id,
    );
    const url = analysis
      ? base + "/analysis/" + analysis.id + "/files/proxy"
      : base + "/assets/" + asset.id + "/content";
    api
      .blob(url, controller.signal)
      .then((blob) => {
        if (!controller.signal.aborted)
          setPreview({ url: URL.createObjectURL(blob), asset });
      })
      .catch((error) => {
        if (!controller.signal.aborted) setPreviewError(explain(error));
      })
      .finally(() => {
        if (!controller.signal.aborted) setPreviewBusy(false);
      });
  }
  return (
    <div className="panel-layout">
      <section className="records record-section">
        <div className="section-heading">
          <h2>원본 자료</h2>
          <span>{data.assets.length}개 자료</span>
        </div>
        <p className="muted">
          원본 파일은 보존합니다. 이용 권리를 승인한 자료만 열 수 있습니다.
        </p>
        {previewError && (
          <p role="alert" className="error">
            {previewError}
          </p>
        )}
        <AnalysisCandidates api={api} data={data} busy={busy} mutate={mutate} />
        {data.assets.length ? (
          data.assets.map((asset) => (
            <article key={asset.id} className="asset-record">
              <div className="asset-format" aria-hidden="true">
                {asset.mime.includes("image")
                  ? "사진"
                  : asset.mime.includes("video")
                    ? "영상"
                    : "음성"}
              </div>
              <div className="asset-detail">
                <div className="record-top">
                  <h3>{asset.source}</h3>
                  <Status status={asset.rights_status} />
                </div>
                <p>
                  {asset.mime} · {(asset.size_bytes / 1024).toFixed(1)}KB
                  {asset.duration_ms
                    ? " · " + (asset.duration_ms / 1000).toFixed(1) + "초"
                    : ""}
                </p>
                <p className="source">이용 근거: {asset.rights_basis}</p>
                <p className="hash">
                  원본 식별값 <code>{asset.hash.slice(0, 16)}</code>
                </p>
                <div className="record-actions">
                  <button
                    disabled={busy || asset.rights_status !== "approved"}
                    onClick={() => open(asset)}
                  >
                    미리보기
                  </button>
                  {!asset.mime.startsWith("image/") && (
                    <button
                      disabled={busy || asset.rights_status !== "approved"}
                      onClick={() =>
                        void mutate(() =>
                          api.json(
                            base + "/assets/" + asset.id + "/analysis",
                            "POST",
                            { expected_revision: data.project.revision },
                          ),
                        )
                      }
                    >
                      무음·장면 후보 분석
                    </button>
                  )}
                  <button
                    disabled={busy}
                    onClick={() =>
                      setReview({
                        type: "asset",
                        id: asset.id,
                        status:
                          asset.rights_status === "approved"
                            ? "revoked"
                            : "approved",
                      })
                    }
                  >
                    {asset.rights_status === "approved"
                      ? "권리 승인 철회"
                      : "이용 권리 검토"}
                  </button>
                </div>
              </div>
            </article>
          ))
        ) : (
          <div className="empty-inline">
            <h3>촬영한 자료를 모아 보세요</h3>
            <p>
              상품 사진, 실사 영상, 녹음한 음성을 올릴 수 있습니다.
              <br />
              파일의 실제 형식과 길이를 확인한 뒤 등록합니다.
            </p>
          </div>
        )}
      </section>
      <section className="entry-box">
        <h2>자료 올리기</h2>
        <form ref={formRef} onSubmit={upload}>
          <label>
            원본 파일
            <input
              type="file"
              name="file"
              required
              accept=".png,.jpg,.jpeg,.wav,.mp4,image/png,image/jpeg,audio/wav,video/mp4"
            />
          </label>
          <p className="field-hint">
            PNG, JPEG, WAV, MP4 · 파일당 50MB 이하
            <br />
            영상·음성 2분 이하
          </p>
          <label>
            자료 출처
            <input
              name="source"
              required
              maxLength={2000}
              placeholder="예: 직접 촬영한 상품 정면"
            />
          </label>
          <label>
            이용 권리 근거
            <textarea
              name="rights_basis"
              required
              maxLength={2000}
              placeholder="직접 제작, 상업 이용 허가 등"
            />
          </label>
          <label>
            동의 자료 (선택)
            <input
              name="consent_ref"
              maxLength={2000}
              placeholder="인물·음성 사용 동의 자료"
            />
          </label>
          <button className="primary" disabled={busy}>
            자료 올리기
          </button>
          <p className="fine-print">등록 후 이용 권리를 별도로 검토합니다.</p>
        </form>
      </section>
      {review && (
        <ReviewModal
          review={review}
          busy={busy}
          onClose={() => setReview(null)}
          onSave={(reason) =>
            void mutate(
              () =>
                api.json(base + "/assets/" + review.id + "/rights", "PATCH", {
                  expected_revision: data.project.revision,
                  status: review.status,
                  reason,
                }),
              () => setReview(null),
            )
          }
        />
      )}
      {preview && (
        <Modal title="원본 미리보기" onClose={() => setPreview(null)}>
          <div className="media-preview">
            {preview.asset.mime.startsWith("image/") ? (
              <img src={preview.url} alt={preview.asset.source} />
            ) : preview.asset.mime.startsWith("video/") ? (
              <video src={preview.url} controls />
            ) : (
              <audio src={preview.url} controls />
            )}
          </div>
          <p>{preview.asset.source}</p>
        </Modal>
      )}
    </div>
  );
}

export function JobsPanel({ api, data, busy, mutate }: PanelProps) {
  const [scenario, setScenario] = useState("success");
  const [reconcile, setReconcile] = useState<JobRead | null>(null);
  const base = "/projects/" + data.project.id;
  const unknown = data.jobs.some((job) => job.status === "submission_unknown");
  function settle(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    void mutate(
      () =>
        api.json("/jobs/" + reconcile!.id + "/reconcile", "POST", {
          status: form.get("status"),
          actual_cost: Number(form.get("actual_cost")),
          evidence_ref: form.get("evidence_ref"),
          reason: form.get("reason"),
        }),
      () => setReconcile(null),
    );
  }
  return (
    <div className="jobs-panel">
      <div className="notice">
        <strong>모의 연결 점검</strong>
        <p>
          현재 작업은 연결과 장애 복구를 확인하는 점검입니다. 영상 생성과 실제
          결제는 수행하지 않습니다.
        </p>
      </div>
      <dl className="cost-strip">
        <div>
          <dt>설정 예산</dt>
          <dd>{money(data.costs.budget_limit_minor, data.costs.currency)}</dd>
        </div>
        <div>
          <dt>모의 예약</dt>
          <dd>{money(data.costs.reserved_minor, data.costs.currency)}</dd>
        </div>
        <div>
          <dt>모의 확정</dt>
          <dd>{money(data.costs.actual_minor, data.costs.currency)}</dd>
        </div>
        <div>
          <dt>결과 미확인 예약</dt>
          <dd>
            {money(data.costs.uncertain_reserved_minor, data.costs.currency)}
          </dd>
        </div>
      </dl>
      <section className="probe-controls">
        <div>
          <h2>작업 연결 확인</h2>
          <p className="muted">점검당 최소 통화 단위 10을 모의 예약합니다.</p>
        </div>
        <div className="probe-action">
          <label>
            점검 상황
            <select
              value={scenario}
              onChange={(event) => setScenario(event.target.value)}
            >
              <option value="success">정상 처리</option>
              <option value="retry_429">일시적 요청 제한 후 복구</option>
              <option value="retry_503">일시적 서버 오류 후 복구</option>
              <option value="reject_400">잘못된 요청 거절</option>
              <option value="response_lost">제출 결과 유실</option>
            </select>
          </label>
          <button
            className="primary"
            disabled={busy || unknown}
            onClick={() =>
              void mutate(() =>
                api.json(base + "/jobs", "POST", {
                  expected_revision: data.project.revision,
                  kind: "provider_probe",
                  provider: "mock",
                  scenario,
                  cost_minor: 10,
                  request_key: crypto.randomUUID(),
                }),
              )
            }
          >
            연결 상태 점검
          </button>
        </div>
      </section>
      {unknown && (
        <p role="status" className="warning">
          제출 결과를 확인할 때까지 예약 비용을 유지하고 새 작업을 중단합니다.
          해당 점검을 확인한 뒤 결과를 기록하세요.
        </p>
      )}
      <section className="record-section">
        <div className="section-heading">
          <h2>작업 내역</h2>
          <span>최신 {data.jobs.length}개</span>
        </div>
        {data.jobs.length ? (
          <div className="job-list">
            {data.jobs.map((job) => (
              <article className="job-record" key={job.id}>
                <div>
                  <h3>
                    {job.kind === "render"
                      ? "로컬 렌더"
                      : job.kind === "storyboard_template"
                        ? "씬 구성"
                        : "연결 점검"}{" "}
                    <code>{job.id.slice(0, 6)}</code>
                  </h3>
                  <p className="muted">
                    {new Date(job.created_at).toLocaleString("ko-KR")} · 제출
                    시도 {job.attempt}회
                  </p>
                </div>
                {job.provider === "local" && job.status === "succeeded" ? (
                  <span className="badge">작업 완료</span>
                ) : (
                  <Status status={job.status} />
                )}
                <div className="record-actions">
                  {job.status === "submission_unknown" ? (
                    <button disabled={busy} onClick={() => setReconcile(job)}>
                      점검 결과 기록
                    </button>
                  ) : ["queued", "submitting", "submitted", "running"].includes(
                      job.status,
                    ) ? (
                    <button
                      disabled={busy || job.cancel_requested}
                      onClick={() =>
                        void mutate(() =>
                          api.json("/jobs/" + job.id + "/cancel", "POST"),
                        )
                      }
                    >
                      {job.cancel_requested ? "취소 확인 중" : "취소 요청"}
                    </button>
                  ) : null}
                </div>
              </article>
            ))}
          </div>
        ) : (
          <p className="empty-note">아직 실행한 작업이 없습니다.</p>
        )}
      </section>
      {reconcile && (
        <Modal title="모의 점검 결과 기록" onClose={() => setReconcile(null)}>
          <form onSubmit={settle}>
            <p>
              모의 제출 결과를 확인하고 비용을 정리합니다. 실제 공급자의 과금
              확인을 대신하지 않습니다.
            </p>
            <label>
              확인 결과
              <select name="status">
                <option value="failed">실패 확인</option>
                <option value="cancelled">취소 확인</option>
              </select>
            </label>
            <label>
              확정할 모의 비용
              <input
                name="actual_cost"
                type="number"
                min="0"
                max={reconcile.reserved_cost}
                step="1"
                required
              />
            </label>
            <label>
              확인 근거
              <input name="evidence_ref" required maxLength={2000} />
            </label>
            <label>
              정리 사유
              <textarea name="reason" required maxLength={2000} />
            </label>
            <div className="actions">
              <button type="button" onClick={() => setReconcile(null)}>
                닫기
              </button>
              <button className="primary" disabled={busy}>
                결과 기록
              </button>
            </div>
          </form>
        </Modal>
      )}
    </div>
  );
}
