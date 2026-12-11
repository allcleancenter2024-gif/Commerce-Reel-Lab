# 데이터 및 API 구현 계약

상태: 전체 목표 계약. 현재 프로젝트·상품/claim·원본/권리·mock 작업/비용을 구현·검증했다. Scene/EDL/단계 승인/export는 미구현이다. 실행 계약은 ../../packages/contracts/openapi.json, 구조 결정은 ../adr/0003-shared-core-and-probe-worker.md를 참조한다.

## 1. 공통 규칙

ID는 UUID, 날짜는 UTC ISO 8601, 텍스트는 Unicode. 시간은 정수 ms, 금액은 최소 통화 단위 정수 또는 Decimal 문자열로 직렬화한다. 한 프로젝트의 currency를 고정하고 다른 통화 비용은 검증된 환산 기록 없이는 합산하지 않는다. revision은 증가하는 양의 정수다.

기존 프로젝트 내용을 변경하는 mutation은 expected_revision을 받으며 불일치는 409와 current_revision을 반환한다. 변경 대상에 대한 소유권 검사는 revision 검사보다 먼저 수행한다. 요청 주체는 인증 계층에서 구한다. 각 job/result/export는 project_id와 revision에 묶는다.

## 2. 엔터티 및 저장 책임

원문의 필수 필드를 모두 유지하고 아래 관계·제약을 추가한다.

| 엔터티 | 필수 데이터와 관계 | 제약 |
|---|---|---|
| Project | id, owner, locale, target_duration_ms, revision, status, budget_limit_minor, currency | duration=15000/30000; budget≥0 |
| Product | id, project_id, sku, specs, source_ref, verified_at | SKU와 근거 추적 |
| Claim | claim_id, project_id, product_id, evidence_ref, approved_by, status | draft/approved/revoked; 승인 시 actor/시각 저장 |
| Asset | id, project_id, hash, mime, duration_ms, source, rights_status, consent_ref, uri | SHA256; 원본 불변; 철회/미승인 차단 |
| Segment | id, project_id, asset_id, source_in_ms, source_out_ms, timeline_in_ms, timeline_out_ms, track, revision | in≥0, out>in; 원본 duration 범위; 트랙별 비겹침 |
| Caption | id, project_id, text, start_ms, end_ms, source_word_ids, locale, revision | STT 원본 word와 편집 시간 연결 |
| Scene | id, project_id, revision, visual, narration, caption_ids, claim_ids, asset_refs, ai_generated | 모든 참조는 동일 프로젝트 |
| Job | id, project_id, revision, kind, provider, model, request_hash, operation_id, status, attempt, reserved_cost, actual_cost, error_code | unique(request_hash, project_id, revision, kind) |
| Approval | id, project_id, revision, stage, actor, timestamp, checks, invalidated_at | 승인 이력 삭제 금지; 유효성 분리 |
| Export | id, project_id, file_hash, profile, revision, asset_uri, qa_report_id | 현재 승인 revision 및 파일 hash 일치 |
| CostEntry | id, project_id, job_id, currency, amount_minor, kind, timestamp | reserve/settle/release/adjust; 원장 변경 이력 |
| Outbox | id, event_type, schema_version, job_id, payload, published_at | job과 같은 트랜잭션 |
| TimelineRevision | project_id, revision, snapshot, parent_revision | 재열기·undo/redo에 사용 |
| TranscriptWord | id, asset_id, text, start_ms, end_ms, confidence | 원본 시간 보존 |
| Metric (P1) | platform, video_id, observed_at, views, clicks, orders, GMV, commission, refunds, ad_cost, currency, source | P0 API/화면 비활성화 |

관계는 PostgreSQL FK로 보호한다. project_id를 포함하는 참조는 다른 프로젝트의 asset/claim/scene을 연결할 수 없게 검사한다. worker lease_token/expires_at/heartbeat_at 및 비용 확정 상태도 Job에 추가한다. migration은 services/api/alembic/에서 단일 관리한다.

## 3. API 목록

아래 경로는 원문 계약을 유지한다. 조회·편집 보조 API는 명시적으로 추가 제안한다.

| 메서드·경로 | 요청 핵심 | 응답·조건 |
|---|---|---|
| POST /projects | locale, target_duration_ms, budget_limit_minor, currency | 201 Project; owner는 인증 주체 |
| POST /projects/{id}/assets | multipart file, source, rights metadata, expected_revision | 201 Asset; 검사 실패 시 등록 금지 |
| POST /projects/{id}/claims | product_id, evidence_ref, text, expected_revision | 201 draft Claim; 생성과 승인 분리 |
| POST /projects/{id}/storyboard | template, approved claim_ids, expected_revision | 202 job_id; 완료 후 draft scenes |
| PATCH /projects/{id}/timeline | expected_revision, segments, captions | 200 새 revision; 원자적 전체 검증 |
| POST /projects/{id}/approve | stage, expected_revision, checks | 200 Approval; 검증·권한 통과 필요 |
| POST /projects/{id}/jobs | kind, expected_revision, provider, input refs | 202 job_id; 예산 예약·중복 방지 |
| GET /jobs/{id} | 인증 주체 | 200 상태/비용/오류; 프로젝트 접근 검사 |
| POST /jobs/{id}/cancel | 취소 사유 | 202 취소 요청; 최종 취소·비용 확정과 구분 |
| GET /projects/{id}/exports/{export_id} | 인증 주체 | 승인·revision·hash 검사 후 파일 |
| GET /projects/{id}/costs | 인증 주체 | 200 예산/예약/확정/불확실 비용 |
| GET /projects, GET /projects/{id} (추가) | pagination | 소유 프로젝트 목록·상세 |
| POST /projects/{id}/products (추가) | sku, specs, source_ref, expected_revision | 상품 입력 |
| PATCH /projects/{id}/claims/{claim_id} (추가) | status, evidence_ref, expected_revision | 근거 승인/철회; 권한·이력 필수 |
| GET /projects/{id}/timeline (추가) | revision 선택 | 편집 snapshot 재열기 |
| GET /projects/{id}/storyboard (추가) | revision 선택 | 생성된 draft scenes 조회 |
| PATCH /projects/{id}/storyboard (추가) | scenes, expected_revision | 대본/씬 사람 수정 |
| POST /projects/{id}/timeline/undo 또는 /redo (추가) | expected_revision | 과거 내용으로 새 revision 생성 |
| POST /projects/{id}/exports (추가) | render_job_id, expected_revision | 201 기존 검수 파일의 export 등록; 새 렌더는 jobs 사용 |

보조 API는 구현 전 OpenAPI에 확정하고 추가 목록을 갱신한다. 상품·claim 승인과 프로젝트 단계 승인은 별도 개념이다. approve는 근거 없는 claim을 암묵적으로 승인할 수 없다.

## 4. 오류·작업 이벤트

오류 형식 제안: error.code, error.message, error.request_id, error.details. 예: REVISION_CONFLICT, BUDGET_EXCEEDED, RIGHTS_NOT_APPROVED, CLAIM_NOT_APPROVED, PROVIDER_DISABLED, SUBMISSION_UNKNOWN.

401 인증 필요, 403/404 권한 없음, 409 revision/상태 충돌, 413 크기 초과, 422 스키마·구간 오류, 429 내부 제한, 503 의존 서비스 불가. 공급자 오류는 정규화하고 비밀 응답을 그대로 반환하지 않는다.

이벤트 envelope: event_id, schema_version, type, occurred_at, project_id, revision, job_id, payload. job.requested / job.status_changed / render.completed / approval.invalidated를 초기 후보로 사용한다. 적어도 한 번 전달을 전제로 소비자를 멱등하게 구현한다.

## 5. 계약 검증 사례

- 15000ms 프로젝트에 14900ms EDL을 제출하면 길이 검증 실패.
- revision=3을 편집한 뒤 revision=2 요청은 409.
- 다른 프로젝트의 claim_id/asset_id 참조 거절.
- 같은 job 중복 요청은 기존 결과를 조회하며 예약비가 두 번 증가하지 않음.
- 예산보다 큰 동시 예약 중 한 요청만 허용되거나 둘 다 거절되어 상한을 넘지 않음.
- submission_unknown은 신규 job으로 우회 재제출되지 않도록 operation/request 연계 확인.
- 자산 권리 철회 후 과거 다운로드 주소로도 새 다운로드 차단.


## 현재 수동 편집 계약

앞 표는 원문 기반 설계다. 실제 요청·응답의 단일 원본은 packages/contracts/openapi.json 및 schemas/다.

- storyboard/timeline GET은 DocumentRead, PATCH는 {expected_revision, document: EditingDocument}다. Scene·segment·caption·word를 원자적으로 저장한다.
- storyboard POST는 빈 수동 템플릿을 만드는 202 local job이다. 기존 문서 교체는 replace_existing=true가 필요하다.
- timeline/from-storyboard는 선택적 voice_asset_id/music_asset_id를 받고 저장된 씬에서 트랙을 다시 만든다.
- timeline/cut은 start_ms/end_ms, cut-source는 word_ids를 받는다. undo/redo는 expected_revision을 받는다.
- jobs POST의 render는 {kind:"render",provider:"local",expected_revision,request_key,profile:"vertical-1080p-30"}다. 기존 provider_probe는 mock 전용이다.
- approve는 stage·checks·expected_revision이며 qa_passed/export_approved에 job_id가 필요하다.
- approvals/renders GET은 현재 승인 및 렌더 기술 QA를 조회한다. renders/{job_id}/preview는 현재 결과의 저해상도 검수 영상만 제공한다.
- exports POST는 job_id·expected_revision이다. exports/{id}?format=mp4|srt|txt는 매번 승인·revision·권리·hash를 검사한다.

draft는 목표보다 짧을 수 있지만 렌더 승인 시 전체 길이·빈 구간·모든 씬 사용·근거/권리·자막 검토를 검사한다. 원본 단어 ID의 시간은 불변이며 caption의 출력 시간과 별개다.

## v0.2.0 운영 계약

Job.reserved_storage_bytes는 최소 통화 단위 비용과 독립적인 바이트 예약이다. 렌더 등록/실행 시 저장량을 검사하고 최종 정산에서 해제한다. 유지보수 중 변경 요청은 503 MAINTENANCE를 반환하며 입력 본문을 로그에 기록하지 않는다. health/ready/OpenAPI의 앱 버전은 0.2.0이고 schema revision은 0004_operations다.

백업·복원·삭제·정리·전역 상태는 네트워크 관리자 API로 노출하지 않고 로컬 scripts/operate.py 운영 명령으로 제공한다.
