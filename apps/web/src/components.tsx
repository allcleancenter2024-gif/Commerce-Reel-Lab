import { VERSION } from "./version";
import { useEffect, useRef, useState } from "react";
import type { FormEvent, ReactNode } from "react";
import { explain, money } from "./api";
import type { Api, ProjectRead } from "./api";

export function Brand() {
  return (
    <span className="brand">
      <img src="/mark.svg" alt="" width="36" height="36" />
      <span>
        Commerce Reel Lab<small>상품 영상 작업실 · v{VERSION}</small>
      </span>
    </span>
  );
}
export function Modal({
  title,
  onClose,
  children,
}: {
  title: string;
  onClose: () => void;
  children: ReactNode;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const dialog = ref.current!;
    const previous =
      document.activeElement instanceof HTMLElement
        ? document.activeElement
        : null;
    dialog.showModal();
    return () => {
      dialog.close();
      if (previous?.isConnected) previous.focus({ preventScroll: true });
      else document.getElementById("main")?.focus({ preventScroll: true });
    };
  }, []);
  return (
    <dialog
      ref={ref}
      onCancel={(event) => {
        event.preventDefault();
        onClose();
      }}
      aria-labelledby="modal-title"
    >
      <div className="modal-heading">
        <h2 id="modal-title">{title}</h2>
        <button
          type="button"
          className="icon-button"
          onClick={onClose}
          aria-label="창 닫기"
        >
          ×
        </button>
      </div>
      {children}
    </dialog>
  );
}
export function Login({
  onConnect,
}: {
  onConnect: (token: string) => Promise<void>;
}) {
  const [key, setKey] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  async function connect(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      await onConnect(key.trim());
    } catch (error) {
      setError(explain(error));
    } finally {
      setBusy(false);
    }
  }
  return (
    <main className="login-page">
      <div className="login-top">
        <Brand />
        <span className="tag">비공개 작업 공간</span>
      </div>
      <div className="login-content">
        <section className="login-story">
          <div className="reel-illustration" aria-hidden="true">
            <span />
            <span />
            <span />
            <i>15 / 30s</i>
          </div>
          <h1>
            상품의 근거부터,
            <br />
            영상의 원본까지.
          </h1>
          <p>
            자료를 모으고, 이용 권리를 확인하고,
            <br />
            검토한 내용으로 다음 작업을 준비하세요.
          </p>
          <ol className="intro-steps">
            <li>상품과 주장에 근거 남기기</li>
            <li>원본 자료의 이용 권리 확인하기</li>
            <li>검토 상태와 작업 비용 살펴보기</li>
          </ol>
        </section>
        <section className="login-form">
          <h2>작업실 연결</h2>
          <p className="muted">발급받은 로컬 접근 키로 연결하세요.</p>
          <form onSubmit={connect}>
            <label>
              접근 키
              <input
                type="password"
                value={key}
                onChange={(e) => setKey(e.target.value)}
                autoComplete="off"
                required
                placeholder="crl_…"
              />
            </label>
            <label className="file-key">
              키 파일 불러오기
              <input
                type="file"
                accept=".key,.txt"
                onChange={async (e) => {
                  const file = e.target.files?.[0];
                  if (file && file.size <= 256)
                    setKey((await file.text()).trim());
                  else setError("접근 키 파일을 확인해 주세요.");
                }}
              />
            </label>
            {error && (
              <p role="alert" className="error">
                {error}
              </p>
            )}
            <button className="primary" disabled={busy || !key.trim()}>
              {busy ? "연결 중…" : "작업실 연결"}
            </button>
          </form>
          <p className="fine-print">
            접근 키는 이 창의 메모리에서만 사용합니다.
            <br />
            페이지를 새로 열면 다시 연결해야 합니다.
          </p>
          <details>
            <summary>접근 키가 없나요?</summary>
            <p>
              저장소 README의 사용자 발급 절차를 따라 키 파일을 만드세요. 공개
              회원가입은 제공하지 않습니다.
            </p>
          </details>
        </section>
      </div>
      <footer>
        로컬 검증 단계 · 외부 게시와 유료 생성은 비활성화되어 있습니다.
      </footer>
    </main>
  );
}
export function NewProject({
  api,
  onClose,
  onCreated,
}: {
  api: Api;
  onClose: () => void;
  onCreated: (project: ProjectRead) => void;
}) {
  const [duration, setDuration] = useState(15000);
  const [budget, setBudget] = useState("50000");
  const [currency, setCurrency] = useState("KRW");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function submit(event: FormEvent) {
    event.preventDefault();
    const amount = Number(budget);
    if (!Number.isSafeInteger(amount) || amount < 0) {
      setError("예산은 0 이상의 정수로 입력해 주세요.");
      return;
    }
    setBusy(true);
    try {
      onCreated(
        await api.json<ProjectRead>("/projects", "POST", {
          locale: "ko-KR",
          target_duration_ms: duration,
          budget_limit_minor: amount,
          currency,
        }),
      );
    } catch (error) {
      setError(explain(error));
    } finally {
      setBusy(false);
    }
  }
  return (
    <Modal title="새 프로젝트" onClose={onClose}>
      <form onSubmit={submit}>
        <fieldset>
          <legend>영상 길이</legend>
          <div className="duration-options">
            {[15000, 30000].map((value) => (
              <label key={value}>
                <input
                  type="radio"
                  name="duration"
                  value={value}
                  checked={duration === value}
                  onChange={() => setDuration(value)}
                />
                {value / 1000}초
              </label>
            ))}
          </div>
        </fieldset>
        <div className="form-grid">
          <label>
            통화
            <select
              value={currency}
              onChange={(e) => setCurrency(e.target.value)}
            >
              <option value="KRW">대한민국 원</option>
              <option value="USD">미국 달러</option>
              <option value="JPY">일본 엔</option>
              <option value="EUR">유로</option>
            </select>
          </label>
          <label>
            예산 (
            {currency === "KRW" ? "원" : currency === "JPY" ? "엔" : "센트"})
            <input
              type="number"
              min="0"
              step="1"
              value={budget}
              onChange={(e) => setBudget(e.target.value)}
              required
            />
          </label>
        </div>
        <p className="muted">
          설정 예산: {money(Number(budget) || 0, currency)}. 현재 작업 비용은
          모의 값으로만 계산합니다.
        </p>
        {error && (
          <p className="error" role="alert">
            {error}
          </p>
        )}
        <div className="actions">
          <button type="button" onClick={onClose}>
            취소
          </button>
          <button className="primary" disabled={busy}>
            {busy ? "만드는 중…" : "프로젝트 만들기"}
          </button>
        </div>
      </form>
    </Modal>
  );
}
export function Status({ status }: { status: string }) {
  const text: Record<string, string> = {
    pending: "검토 대기",
    draft: "초안",
    approved: "승인됨",
    revoked: "철회됨",
    queued: "대기",
    submitting: "제출 중",
    submitted: "제출됨",
    running: "실행 중",
    succeeded: "점검 완료",
    failed: "실패",
    cancelled: "취소됨",
    submission_unknown: "결과 확인 필요",
  };
  const tone = ["approved", "succeeded"].includes(status)
    ? "good"
    : ["revoked", "failed", "submission_unknown"].includes(status)
      ? "warn"
      : "";
  return <span className={"status " + tone}>{text[status] ?? status}</span>;
}
