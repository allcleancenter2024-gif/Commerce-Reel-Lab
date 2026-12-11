import type { AssetRead } from "../../../packages/contracts/generated/AssetRead";
import type { ClaimRead } from "../../../packages/contracts/generated/ClaimRead";
import type { ProductRead } from "../../../packages/contracts/generated/ProductRead";
import type { ProjectRead } from "../../../packages/contracts/generated/ProjectRead";
import type { ProjectList } from "../../../packages/contracts/generated/ProjectList";
import type { CostSummary } from "../../../packages/contracts/generated/CostSummary";
import type { JobRead } from "../../../packages/contracts/generated/JobRead";

export type {
  AssetRead,
  ClaimRead,
  ProductRead,
  ProjectRead,
  ProjectList,
  CostSummary,
  JobRead,
};
export interface WorkspaceData {
  project: ProjectRead;
  assets: AssetRead[];
  products: ProductRead[];
  claims: ClaimRead[];
  jobs: JobRead[];
  costs: CostSummary;
}
export class RequestError extends Error {
  constructor(
    public code: string,
    public status: number,
  ) {
    super(code);
  }
}
export function explain(error: unknown) {
  if (!(error instanceof RequestError))
    return "연결을 확인한 뒤 다시 시도해 주세요.";
  const messages: Record<string, string> = {
    MAINTENANCE:
      "백업 또는 점검 중입니다. 잠시 후 다시 시도해 주세요. 입력 내용은 유지됩니다.",
    STORAGE_PRESSURE:
      "저장 공간이 부족합니다. 운영 상태와 정리 대상을 확인해 주세요.",
    RENDER_STORAGE_LIMIT:
      "렌더 작업의 저장 공간 상한을 넘었습니다. 사용한 자료와 구간을 줄여 주세요.",
    APPROVAL_REQUIRED: "현재 버전의 이전 단계 승인을 먼저 완료해 주세요.",
    DOCUMENT_EXISTS:
      "빈 구성으로 교체하려면 현재 문서 교체를 직접 선택해 주세요.",
    CONTENT_REQUIRED: "씬과 원본 자료를 먼저 등록해 주세요.",
    CLAIM_REQUIRED: "대본·자막에 확인한 주장 근거를 연결해 주세요.",
    CLAIM_NOT_APPROVED: "연결한 주장 근거를 먼저 승인해 주세요.",
    CAPTION_REVIEW_REQUIRED: "수정된 자막의 내용과 타이밍을 검토해 주세요.",
    DURATION_MISMATCH: "화면 트랙의 전체 길이를 목표 영상 길이에 맞춰 주세요.",
    SCENE_DURATION_MISMATCH: "씬 길이의 합을 목표 영상 길이에 맞춰 주세요.",
    TIMELINE_GAP: "화면 트랙의 빈 구간을 채워 주세요.",
    SCENE_ASSET_MISMATCH:
      "화면 트랙의 원본과 해당 씬의 원본을 일치시켜 주세요.",
    SOURCE_RANGE_EXCEEDED: "원본 길이를 넘지 않도록 구간을 조정해 주세요.",
    INVALID_AUDIO_ASSET: "음성 스트림이 있는 승인된 파일을 선택해 주세요.",
    INVALID_CUT:
      "삭제 구간을 확인해 주세요. 한 프레임 이상의 내용이 남아야 합니다.",
    WORD_TIME_IMMUTABLE:
      "저장된 원본 시간은 고칠 수 없습니다. 새 전사 항목으로 교정해 주세요.",
    WORD_NOT_ON_TIMELINE: "선택한 단어의 원본 구간이 타임라인에 없습니다.",
    RENDER_STALE: "현재 버전으로 다시 렌더한 영상을 선택해 주세요.",
    EXPORT_HASH_MISMATCH:
      "영상 파일의 무결성 검사가 실패했습니다. 다시 렌더해 주세요.",
    REVISION_CONFLICT:
      "프로젝트가 변경되어 최신 내용을 불러왔습니다. 입력 내용을 확인하고 다시 저장해 주세요.",
    BUDGET_EXCEEDED: "예약되지 않은 예산이 부족합니다.",
    RIGHTS_NOT_APPROVED: "자료의 이용 권리를 먼저 승인해 주세요.",
    UPLOAD_TOO_LARGE: "파일은 50MB 이하로 올려 주세요.",
    UNSAFE_FILENAME: "폴더 경로가 포함되지 않은 파일을 선택해 주세요.",
    MIME_MISMATCH: "파일의 실제 형식과 표시된 형식이 다릅니다.",
    INVALID_MEDIA: "파일을 읽을 수 없습니다. 원본 형식을 확인해 주세요.",
    UNSUPPORTED_MEDIA: "PNG, JPEG, WAV, MP4 파일을 선택해 주세요.",
    MEDIA_DURATION_EXCEEDED: "영상과 음성은 2분 이하로 올려 주세요.",
    SUBMISSION_UNKNOWN:
      "이전 제출 결과를 먼저 확인해 주세요. 새 작업은 잠시 중단됩니다.",
    STORAGE_QUOTA_EXCEEDED: "프로젝트의 저장 공간 한도를 초과했습니다.",
    JOB_CAPACITY_EXCEEDED: "진행 중인 작업을 마친 뒤 다시 시도해 주세요.",
    SKU_EXISTS: "같은 상품 코드가 이미 등록되어 있습니다.",
  };
  if (error.status === 401) return "접근 키를 확인하고 다시 연결해 주세요.";
  if (error.status === 413)
    return "요청 크기가 허용 범위를 넘었습니다. 파일은 50MB 이하로 선택해 주세요.";
  if (error.status === 422)
    return messages[error.code] ?? "입력값과 파일을 확인해 주세요.";
  return (
    messages[error.code] ??
    "요청을 완료하지 못했습니다. 새로고침 후 다시 시도해 주세요."
  );
}
export function createApi(token: string) {
  async function response(
    path: string,
    method = "GET",
    body?: unknown,
    signal?: AbortSignal,
  ) {
    const headers = new Headers({ Authorization: "Bearer " + token });
    const form = body instanceof FormData;
    if (body !== undefined && !form)
      headers.set("Content-Type", "application/json");
    const result = await fetch("/api" + path, {
      method,
      headers,
      signal,
      cache: "no-store",
      body: body === undefined ? undefined : form ? body : JSON.stringify(body),
    });
    if (!result.ok) {
      const data = await result.json().catch(() => null);
      throw new RequestError(data?.error?.code ?? "HTTP_ERROR", result.status);
    }
    return result;
  }
  async function json<T>(
    path: string,
    method = "GET",
    body?: unknown,
    signal?: AbortSignal,
  ): Promise<T> {
    return (await response(path, method, body, signal)).json();
  }
  async function workspace(
    id: string,
    signal?: AbortSignal,
  ): Promise<WorkspaceData> {
    const base = "/projects/" + id;
    const [project, assets, products, claims, jobs, costs] = await Promise.all([
      json<ProjectRead>(base, "GET", undefined, signal),
      json<AssetRead[]>(base + "/assets", "GET", undefined, signal),
      json<ProductRead[]>(base + "/products", "GET", undefined, signal),
      json<ClaimRead[]>(base + "/claims", "GET", undefined, signal),
      json<JobRead[]>(base + "/jobs", "GET", undefined, signal),
      json<CostSummary>(base + "/costs", "GET", undefined, signal),
    ]);
    return { project, assets, products, claims, jobs, costs };
  }
  return {
    json,
    workspace,
    blob: async (path: string, signal?: AbortSignal) =>
      (await response(path, "GET", undefined, signal)).blob(),
  };
}
export type Api = ReturnType<typeof createApi>;
// Bounded cache avoids rebuilding locale data for every cost cell and poll.
const moneyFormatters = new Map<string, Intl.NumberFormat>();
export function money(value: number, currency: string) {
  if (!Number.isSafeInteger(value)) return "금액 확인 필요";
  let formatter = moneyFormatters.get(currency);
  if (!formatter) {
    formatter = new Intl.NumberFormat("ko-KR", {
      style: "currency",
      currency,
    });
    if (moneyFormatters.size >= 16) moneyFormatters.clear();
    moneyFormatters.set(currency, formatter);
  }
  if (currency !== "USD" && currency !== "EUR")
    return formatter.format(BigInt(value));
  const amount = BigInt(value);
  const major = amount / 100n;
  const fraction = (amount < 0n ? -amount : amount) % 100n;
  const formattedMajor = major === 0n && value < 0 ? -0 : major;
  return formatter
    .formatToParts(formattedMajor)
    .map((part) =>
      part.type === "fraction" ? String(fraction).padStart(2, "0") : part.value,
    )
    .join("");
}
