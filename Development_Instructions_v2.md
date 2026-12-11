# Commerce Reel Lab — 개발 지시서 v2.0
2026-12-11 | 구현 계약 초안 | 개발 계획서 v2.0과 함께 적용

## 1. 목적 및 작업 원칙
2인 8~10주 제한 MVP를 구현한다. Vrew의 기능군만 참고하며 디자인/브랜드/유료 자산을 복제하지 않는다. P0 외 기능은 feature flag로 차단하고 모형 구현을 완료로 표시하지 않는다. 기존 계획서 07~11절의 주요 기능을 아래 수락 기준으로 구체화한다. API 자격·연령 요건·권리 조건을 준수한다. 초기에는 로컬/비공개 검증 및 수동 내보내기만 제공한다.

## 2. 저장소 및 실행 환경
```text
commerce-reel-lab/
  apps/web/       React + TypeScript
  services/api/   FastAPI, SQLAlchemy, Alembic
  services/worker/ queue, FFmpeg, STT, providers
  packages/contracts/ JSON Schema, generated types
  infra/          compose.yaml, env.example, migrations
  tests/          unit, integration, e2e, fixtures
  docs/           ADR, runbook, model-manifest, QA reports
```
Compose: web, api, worker, postgres, redis, storage(로컬 파일 또는 S3 호환). CPU 기본, GPU 선택 profile. 이미지 버전 고정, non-root, healthcheck, DB migration, persistent volume, 개발용 비밀키 예제는 빈 값. LM Studio는 호스트에서 별도 실행. host.docker.internal 연결을 OS별 테스트하고 인증/방화벽을 적용. Docker socket을 앱에 마운트하지 않는다. 시작 명령은 README에 `docker compose up --build`로 문서화하되 실제 설치 후 검증한다.

## 3. 필수 데이터 계약
| 엔터티 | 필수 필드 |
|---|---|
| Project | id, owner, locale, target_duration_ms, revision, status, budget_limit_minor, currency |
| Product / Claim | sku, specs, source_ref, verified_at / claim_id, evidence_ref, approved_by, status |
| Asset | id, hash, mime, duration_ms, source, rights_status, consent_ref, uri |
| Segment | id, asset_id, source_in_ms, source_out_ms, timeline_in_ms, timeline_out_ms, track, revision |
| Caption | id, text, start_ms, end_ms, source_word_ids, locale, revision |
| Scene | id, visual, narration, caption_ids, claim_ids, asset_refs, ai_generated |
| Job | id, provider, model, request_hash, operation_id, status, attempt, reserved_cost, actual_cost, error_code |
| Approval / Export | revision, actor, timestamp, checks / id, file_hash, profile, revision |
| Metric (P1) | platform, video_id, observed_at, views, clicks, orders, GMV, commission, refunds, ad_cost, currency, source |

시간은 정수 ms; 구간은 [in,out), 음수/역전 금지. timeline 겹침은 트랙별 제한, 총 영상 길이는 선택 템플릿과 일치. 가격·스펙 주장에는 승인된 claim_id 필수. 사용자 수정 시 revision 증가 및 해당 승인 무효화. 원본 hash 불변. optimistic concurrency(If-Match 또는 revision), 충돌 409. 금액은 최소 통화 단위 또는 Decimal, 부동소수점 금지.

## 4. API 및 상태 계약
| 메서드 | 경로 | 결과 |
|---|---|---|
| POST | /projects | 프로젝트 생성 201 |
| POST | /projects/{id}/assets | 파일 검사 및 등록 201 |
| POST | /projects/{id}/claims | 주장 후보 등록 |
| POST | /projects/{id}/storyboard | 승인 가능한 씬 초안 202 |
| PATCH | /projects/{id}/timeline | revision 검사, EDL 변경 |
| POST | /projects/{id}/approve | 승인 대상 revision 기록 |
| POST | /projects/{id}/jobs | 생성/렌더 작업 202 + job id |
| GET | /jobs/{id} | 상태·비용·오류 |
| POST | /jobs/{id}/cancel | 가능한 취소, 과금 상태 유지 |
| GET | /projects/{id}/exports/{export_id} | 권한 검사 후 파일 |
| GET | /projects/{id}/costs | 예약/확정/불확실 비용 |

프로젝트: draft → facts_verified → storyboard_approved → generating → rendered → qa_passed → export_approved → exported. 변경 시 해당 단계 이후 승인 무효화. Job: queued → submitting → submitted → running → succeeded/failed/cancelled; 응답 유실은 submission_unknown. 400/401/403은 자동 반복 금지, 429/5xx는 지수 백오프+지터(최대 3회, 공급자 정책 우선). 외부 제출의 멱등성이 없으면 unknown에서 자동 재제출 금지. DB unique(request_hash, project, revision, kind), 트랜잭션 outbox, worker lease 및 heartbeat로 복구. 내부 멱등성은 외부 중복 과금 보장을 뜻하지 않는다.

## 5. 모델 연결 지시
Provider interface: capabilities(), estimate(), submit(), poll(), cancel(), normalize(), healthcheck(). 동기 LLM도 공통 job 결과로 저장. Manifest에 실제 model ID, SDK, endpoint, 입력·출력, 사용 가능 지역, 권리, 단가, 확인일, 대체 경로 기록.
OpenAI: JSON Schema 구조화 출력, 거절·불완전 응답 검출, 근거 없는 주장은 draft로 유지. Gemini: 상품 이미지/영상 분석과 번역; 결과는 사실 인증 아님. Flow: 사용자가 내보낸 클립 import, UI 자동화 금지. Veo: 공식 API long-running operation ID 저장, 지원 클립 길이/비율 확인, 실패 시 실사 사용. Lyria: 공식 API 또는 권리 확보 음원, 음악 트랙 별도. LM Studio: 로컬 LLM, 실제 모델별 JSON/한국어 benchmark, 인터넷 없이 로컬 처리 가능한 범위 표시. TTS: 기존 speech 모델 종료일 2027-01-06 고려, gpt-realtime-2.1-mini용 신규 인터페이스 검증 또는 대체 공급자; 음성 파일 업로드 fallback. 모든 공급자 mock 구현 필수.

## 6. 편집·렌더 구현
1. ffprobe로 입력 길이·회전·SAR·코덱·오디오 검출; 허가된 파일만 등록. 2. STT 결과의 단어/구간 타임스탬프 보존; 불확실 구간 사용자 교정. 3. 무음 검출은 후보만 표시, 기본 제안 500ms 이상/−35dB(튜닝 필요); 실제 삭제는 EDL로 적용. 4. 편집 시간 재계산 및 SRT 생성, 단순 자막 수정은 컷 변경과 분리. 5. 프록시/썸네일 생성, 화면 자르기·상품 가림 체크. 6. FFmpeg에서 1080×1920, 30fps, H.264/AAC, yuv420p, SAR 1:1, 한국어 폰트 사용권 확인, 자막 ASS 및 SRT 별도. 7. 음악 ducking, 음성 우선, 내부 목표 −14~−16 LUFS 및 −1 dBTP 이하; 측정 후 조정. 8. 출력 ffprobe 검사, 해시 저장, 권리/주장/AI 표시 검수 후 다운로드. 자막 안전 영역은 플랫폼 UI 변동에 따라 실제 기기 확인. 명령 인수 배열 사용, shell interpolation 금지.

## 7. 화면 요구
프로젝트 목록, 상품 근거 입력·승인, 원고/씬 편집, 자막 목록, 프록시 영상, 간단 타임라인, 작업 큐·비용, 검수함, 내보내기. 360/768/1440px 대응; 모바일은 검수 중심. 상태/오류/예산 경고를 텍스트로 표시. 키보드 포커스, 레이블, 충분한 명암, undo/redo. 3개 템플릿(문제→시연→결과, 비교, 사용법). 15/30초 선택. 가격/상품효능·가짜 후기 자동 승인 금지.

## 8. 테스트 및 출시 기준
| ID | 테스트 | 합격 기준 |
|---|---|---|
| T01 | 공급자 실제 연결 | G0에서 5개 한국어 샘플, 실제 ID/비용/권리 기록; 미승인 공급자 disabled |
| T02 | JSON/근거 | 잘못된 스키마 거절, 미승인 주장 0건 내보내기 |
| T03 | EDL | 무음 삭제/undo/redo/재열기 후 시간 일치, 원본 해시 불변 |
| T04 | 자막 | 깨끗한 음성 CER≤10%, p95 싱크≤250ms; 소음 샘플 별도 기록 |
| T05 | 장면 | 정답 컷 ±0.5초 기준 F1≥0.85 |
| T06 | 렌더 | 20편 중 ≥19 성공, 성공 파일 포맷/길이 ±1프레임 검증 |
| T07 | 실패 | 429, 5xx, timeout, worker 종료, 제출 응답 유실에서 안전 복구 |
| T08 | 예산 | 잔액보다 예약비 큰 요청 거절, unknown 자동 재제출 없음 |
| T09 | 권리 | 미승인/철회 자산 차단, 개인정보 삭제 |
| T10 | 보안 | 다른 프로젝트 접근 403/404, 경로 탈출/SSRF/위조 MIME 차단 |
| T11 | UI | 360/768/1440px, 키보드/스크린리더 기본 검사 |
| T12 | 복원 | DB+asset 백업으로 프로젝트 열기/동일 EDL 재렌더 |
| T13 | 실제 상품 | 5개 SKU에서 상품 외형/주장 사람 승인, 가짜 후기 없음 |

테스트 표본: 5개 상품×4 변형=20편, 15/30초 혼합, 세로/가로 원본, 깨끗한 음성/소음 포함. 한국어 정답 전사와 컷 타임코드 수동 작성. CER=(삽입+삭제+치환)/정답 문자수; 공백·문장부호 정규화 규칙 기록. p95는 수동 기준 경계의 절대 오차. 렌더 성공률은 표본 결과이지 장기 SLA 아님. 성능은 장비별 벤치마크(렌더 벽시계, p50/p95, RAM, 디스크, API 비용); 목표 시간은 G0에서 확정.

## 9. 보안·권리·운영
업로드 용량·길이·동시 작업 제한, MIME magic 검사, 임시 파일 정리, PDF/URL은 P1 별도 샌드박스와 SSRF 방어. 경로 정규화, 권한 체크, TLS(외부 접속 시), 비밀키 서버 저장, 로그에서 개인정보/키 제거. 삭제 요청 시 원본·파생본·보존 정책에 따른 백업 처리. 라이선스·동의·생성 모델·출처·해시 기록. 초기 수동 게시 및 태그; 공개 자동 업로드는 제외. 모니터링은 job ID, latency, 오류 분류, 예약/실제 비용, 저장량. DB/파일 일관 백업과 복원 리허설.

## 10. 개발 순서 / 완료 정의
W1 G0 PoC, W2 인프라, W3 상품·대본, W4~5 편집, W6 렌더·음성, W7 QA·비용, W8 수락, W9~10 여유. 각 PR에는 테스트·마이그레이션·문서·오류 처리·보안 검토 포함. G0 미통과 공급자는 기능 제외; G2 필수 항목 실패 시 출시 보류. 납품: 소스, lockfile, Compose, env.example, DB migration, mock fixture, 실제 검증 로그(비밀 제거), 테스트 보고서, 설치/복원/운영 문서, 알려진 결함 및 P1 backlog. 실제 계정·PC·유료 호출은 아직 검증하지 않았으므로 이 문서는 구현 완료 증명서가 아니다.

## 11. 근거 원장
A1 기존 Development_Plan.md, A2 최초 Vrew 첨부 이미지 3장. 아래는 개발 계획서와 동일한 공식 출처 ID.
- [R1] [Vrew 공식 기능](https://vrew.ai/ko/?redirect=false) — 2026-12-11 공개 문서 검색 확인
- [R2] [Vrew 텍스트 편집](https://vrew.ai/ko/feature/text-based-video-editing/) — 2026-12-11 공개 문서 검색 확인
- [R3] [OpenAI Structured Outputs](https://developers.openai.com/api/docs/guides/structured-outputs) — 2026-12-11 공개 문서 검색 확인
- [R4] [OpenAI TTS 및 이전 안내](https://developers.openai.com/api/docs/guides/text-to-speech) — 2026-12-11 공개 문서 검색 확인
- [R5] [OpenAI 종료 일정](https://developers.openai.com/api/docs/deprecations) — 2026-12-11 공개 문서 검색 확인
- [R6] [Google Flow](https://support.google.com/flow/answer/16353333?hl=en) — 2026-12-11 공개 문서 검색 확인
- [R7] [Google Flow 크레딧](https://support.google.com/flow/answer/16526234?hl=en) — 2026-12-11 공개 문서 검색 확인
- [R8] [Google 영상 생성 모델·인터페이스](https://googlecloudplatform.github.io/genmedia-creative-studio/core/foundation-models/) — 2026-12-11 공개 문서 검색 확인
- [R9] [Lyria 음악 API](https://docs.cloud.google.com/gemini/platform/models/music/generate-music?hl=en) — 2026-12-11 공개 문서 검색 확인
- [R10] [Gemini 가격](https://ai.google.dev/gemini-api/docs/pricing?hl=ko) — 2026-12-11 공개 문서 검색 확인
- [R11] [LM Studio 개발자 문서](https://lmstudio.ai/docs/developer) — 2026-12-11 공개 문서 검색 확인
- [R12] [Docker GPU](https://docs.docker.com/compose/how-tos/gpu-support/) — 2026-12-11 공개 문서 검색 확인
- [R13] [Docker 네트워크](https://docs.docker.com/compose/how-tos/networking/) — 2026-12-11 공개 문서 검색 확인
- [R14] [FFmpeg 필터](https://ffmpeg.org/ffmpeg-filters.html) — 2026-12-11 공개 문서 검색 확인
- [R15] [YouTube 업로드 API](https://developers.google.com/youtube/data/guides/uploading_a_video) — 2026-12-11 공개 문서 검색 확인
- [R16] [YouTube 상품 태그](https://support.google.com/youtube/answer/10191533?hl=en) — 2026-12-11 공개 문서 검색 확인