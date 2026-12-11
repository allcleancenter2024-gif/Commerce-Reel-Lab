# Commerce Reel Lab — 구현 설계

상태: 전체 목표 설계. 현재 구현은 공통 core, 프로젝트·근거/원본·mock 작업/비용, 수동 편집 snapshot·CPU 렌더·단계 승인·export와 React 작업실이다. 실제 구조 결정은 ../adr/0003-shared-core-and-probe-worker.md, 후속 결정은 ../adr/0004-versioned-manual-editing-and-local-render.md, 현재 검증은 ../qa/reports/MANUAL_RENDER_2026-12-11.md를 참조한다.

## 1. 제품 흐름과 경계

프로젝트 생성 → SKU·근거 및 원본 등록 → 주장/권리 확인 → 대본·씬 초안 → 사람 승인 → 편집·자막 교정 → 생성/렌더 → 기술·내용 QA → 최종 승인 → 다운로드. 15초/30초, 문제→시연→결과·비교·사용법의 세 템플릿만 P0에 포함한다.

```mermaid
flowchart LR
  UI["React / TypeScript"] --> API["FastAPI / 접근 제어"]
  API --> DB[("PostgreSQL / outbox / 비용 원장")]
  API --> Store[("원본·파생 파일")]
  DB --> Relay["outbox relay"]
  Relay --> Redis["Redis / 작업 알림"]
  Redis --> Worker["worker / lease / heartbeat"]
  Worker --> Providers["LLM · STT · TTS · 영상 · 음악 adapter"]
  Worker --> Media["ffprobe / FFmpeg"]
  Worker --> DB
  Worker --> Store
```

Redis는 실행 알림을 전달하고 PostgreSQL은 작업 상태의 기준이 된다. 로컬 storage는 별도 서비스 없이 API/worker의 공용 볼륨으로 시작할 수 있다. S3 호환 저장소는 같은 인터페이스로 교체한다.

## 2. 모듈과 책임

| 모듈 | 주요 구성 | 경계 |
|---|---|---|
| web | projects, evidence, storyboard, editor, jobs, review | 비밀키·공급자 직접 호출 금지; 서버 검증이 최종 기준 |
| API routes | 입력 검증, 인증 주체, 응답 변환 | 비즈니스 규칙과 SQL을 route에 누적하지 않음 |
| API application | use case, 트랜잭션, 승인·비용 정책 | 도메인 규칙 및 repository 호출 조합 |
| domain | 상태 전이, EDL, 예산, 승인 무효화 | 외부 SDK와 HTTP에 의존하지 않는 순수 규칙 |
| persistence | SQLAlchemy model, repository, Alembic | SQLite 대체 검증 금지; PostgreSQL 기준 |
| worker | dispatch, recovery, provider, media | API를 import하여 실행하지 않음; 공통 Python 패키지 경계 확정 필요 |
| contracts | JSON Schema, 이벤트 버전, generated types | Python·TypeScript 간 필드와 enum 일치 검사 |

API와 worker가 공유할 도메인 규칙은 초기 패키징 작업에서 단일 Python distribution 또는 별도 공통 패키지로 결정한다. 코드 복제는 피하고 ADR에 의존 관계를 기록한다.

## 3. 프로젝트 상태와 승인

기본 상태는 draft → facts_verified → storyboard_approved → generating → rendered → qa_passed → export_approved → exported.

- facts_verified: 사용한 모든 주장에 근거와 사람 승인, 자산에 권리 확인.
- storyboard_approved: 현재 revision의 씬·대본 승인.
- generating: 승인 revision의 작업 제출 허용, 예산 예약 성공.
- rendered: 결과 파일 존재·hash 및 기술 검증 결과 저장.
- qa_passed: 기술 검사와 상품/권리/주장/AI 표시 확인.
- export_approved: actor·revision·checks 기록.
- exported: 권한 검사 후 승인된 export 다운로드 기록.

모든 사용자 내용 변경은 revision을 증가시킨다. 변경 종류별로 가장 이른 영향 단계부터 승인·파생 결과를 무효화한다. 상품 근거/권리 변경은 facts_verified부터, 대본·컷·자막 변경은 storyboard_approved부터 재검토한다. 렌더 대상 revision은 불변 snapshot으로 고정한다. 작업 중 수정된 결과는 과거 revision 결과로 보관하고 현재 프로젝트 상태를 승격시키지 않는다.

## 4. 작업·비용 처리

1. 프로젝트 행 잠금 또는 동등한 원자적 조건 갱신으로 budget과 revision을 확인한다.
2. 동일 트랜잭션에서 job, 비용 예약, outbox를 기록한다.
3. relay가 Redis에 알린다. 중복 알림은 job lease와 유일 제약으로 흡수한다.
4. worker는 lease_token·만료·heartbeat를 기록하고 유효 lease를 가진 실행자만 결과를 갱신한다.
5. 제출 직전에 submitting을 저장하고, 응답을 받으면 operation_id를 영속화한다.
6. 제출 응답 유실·제출 중 worker 종료는 submission_unknown으로 분류한다. 멱등성 또는 공급자 조회로 확인될 때만 복구하며 무조건 재제출하지 않는다.
7. 성공·실패·취소의 공급자 과금 확인 후 예약을 확정/해제한다. 불확실 비용은 보수적으로 예약 유지하고 별도 표시한다.

job: queued → submitting → submitted → running → succeeded/failed/cancelled. 동기 공급자는 저장된 제출 결과를 거쳐 즉시 완료 가능하다. 취소 요청은 공급자의 취소·과금 확인과 구분하며 응답 유실을 cancelled로 덮지 않는다. 400/401/403은 자동 재시도하지 않는다. 429/5xx는 공급자 정책 우선, 지수 백오프+지터로 최대 3회 재시도하되 제출 불확실 상태에는 적용하지 않는다.

## 5. 미디어 파이프라인

업로드 격리 → magic MIME/용량/권리 검사 → ffprobe → SHA256 원본 등록 → 프록시·썸네일 → STT word timestamps → 무음/컷 후보 → EDL 편집 → 자막 매핑 → 렌더 plan → FFmpeg → ffprobe/음량 검사 → QA.

- 원본 경로와 hash는 불변. 파생물은 project/revision/job 단위로 분리한다.
- 시간은 정수 ms, 구간은 [in,out). 속도 변경은 P0 제외 설계로 두어 원본/편집 구간 길이를 동일하게 유지한다.
- 트랙별 겹침 규칙을 정의하고, 컷 삭제 시 영상·음성·자막에 같은 시간 변환을 적용한다.
- 자막 문자열 수정은 컷을 바꾸지 않는다. undo/redo는 EDL 및 자막 snapshot으로 기록하고 재열기 후 복구한다.
- 무음 500ms/−35dB는 제안 초기값이며 사용자 선택 전에는 삭제하지 않는다.
- 출력: 1080×1920, 30fps, H.264/AAC, yuv420p, SAR 1:1; ASS burn-in 및 별도 SRT/TXT.
- 렌더 duration은 목표 길이 ±1프레임으로 검사한다. 장비별 성능 및 음량 목표는 실측한다.
- subprocess 인수 배열만 사용하고 경로·폰트·filter 입력을 검증한다.

## 6. 공급자 연결

공통 capabilities/estimate/submit/poll/cancel/normalize/healthcheck interface를 정의한다. 모든 공급자에 mock과 장애 시나리오를 제공한다. G0 미통과 adapter는 disabled. Flow는 사용자가 내보낸 파일 import만 허용한다.

원문에 기재된 모델 ID·종료 일정·요금은 이 설계에서 외부 재검증하지 않았다. 구현 시 공식 문서와 실제 계정으로 확인하고 model-manifest에 확인일·증거를 남긴 뒤 선택한다. 대체 경로는 실사, 허가 음악, 음성 업로드다.

## 7. 보안·운영 기본값

외부 공개 전에는 loopback 바인딩과 실제 인증·프로젝트 소유권 검사를 기본으로 한다. owner를 요청 body에서 신뢰하지 않는다. 업로드 경로 정규화, MIME 검사, 제한값, 개인정보 삭제 및 로그 마스킹을 구현한다. URL/PDF import는 P1이며 P0에서 비활성화한다. Docker socket 마운트 금지, non-root, 이미지 버전 고정, healthcheck, 영속 볼륨 및 DB+파일 일관 복원을 요구한다.
