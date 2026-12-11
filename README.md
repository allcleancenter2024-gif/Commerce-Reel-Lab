# Commerce Reel Lab v0.2.3

상품 근거·권리·원본을 확인하고 수동 편집·15/30초 로컬 렌더·검수·내보내기를 수행하는 로컬·비공개 MVP.

## 문서 기준

[개발 계획서 v2.0](Development_Plan_v2.md)는 범위·일정·게이트의 기준이며, [개발 지시서 v2.0](Development_Instructions_v2.md)는 구현 명세다. 원문과 AGENTS.md는 보존한다. AGENTS.md의 미구현 구조·도구 설명은 초기 상태이며 현재 실행 구조와 검증 명령은 이 README 및 최신 작업표를 따른다. [작업표](docs/planning/IMPLEMENTATION_BACKLOG.md)와 [수락표](docs/qa/ACCEPTANCE_MATRIX.md)에서 구현 상태를 추적한다.

[v0.2.3 검증 보고서](docs/qa/reports/STAGE_REPORTING_2026-12-12.md): 백엔드 133개, Windows 단위 82개, 전체 브라우저 6개 통과. 실제 G0는 준비 자료 부재로 대기 중이다.

## 단계별 완료 보고서

[전체 반응형 대시보드](docs/stages/index.html)에서 완료·진행·대기를 확인할 수 있다. 각 단계의 Markdown 보고서와 독립 HTML을 함께 제공한다. 새 단계가 끝나면 [생성 절차](docs/runbooks/STAGE_REPORTING.md)에 따라 기록하고 일치를 검사한다.

## 현재 사용할 수 있는 기능

- React 작업실: 프로젝트 생성, 상품·주장 입력 및 사람 검토, 원본 업로드·권리 승인/철회·미리보기.
- API: Bearer 인증·접근 철회, 프로젝트 소유권, revision 충돌 검사, 변경 감사 기록.
- 원본: PNG/JPEG/WAV/MP4 시그니처·MIME·ffprobe 검사, SHA256, 파일/길이/해상도/저장소 상한.
- 작업: mock 전용 연결 점검, 동일 요청 재사용, 동시 예산 예약, 취소, 비용 원장, 불확실 제출 조정.
- worker: DB outbox와 Redis 알림, lease/heartbeat/fencing, 제출 중 종료의 보수적 복구.
- 운영: 일관 백업·격리 복원·동일 EDL 재렌더, 삭제 원장·고아 정리·보존, 저장/렌더 상한과 상태 경보.

- 분석 보조: 승인된 영상/음성의 무음·장면 후보, 프록시·영상 썸네일, 선택 무음 구간의 EDL 삭제. [사용 절차](docs/runbooks/MEDIA_ANALYSIS.md).
- 편집: 3개 빈 씬 구성, 대본·자막·원본 시간 전사, EDL·구간 삭제·undo/redo·snapshot.
- 로컬 렌더: 승인된 이미지/영상·업로드 음성/음악으로 Full HD 세로 영상, ASS/SRT/TXT, 기술·음량 검사.
- 검수·내보내기: 현재 revision·렌더에 대한 사람 승인, 검수 프록시, 승인 후 MP4/SRT/TXT 다운로드.

실제 STT/TTS·자동 생성 공급자는 비활성화되어 있다. 내레이션 글은 자동으로 음성 변환되지 않는다. 로컬 작업은 과금 0으로 표시하며 CPU·저장 비용을 의미하지 않는다. 모의 점검 비용은 실제 과금이 아니다. G0/G1/G2는 미통과다.

[v0.2.2 검증 보고서](docs/qa/reports/G0_QUALITY_VALIDATION_2026-12-12.md): 백엔드 122개, Windows 단위 71개, 브라우저 3개, DB/파일 격리 복원·재렌더 통과. 실제 공급자 G0는 자료·설정 미준비로 대기 상태다.

[G0 준비·품질 측정 절차](docs/runbooks/PROVIDER_QUALITY_VALIDATION.md): 실제 자료·프로젝트 키·모델·권리·예산 준비 여부를 검사하고 CER·싱크 p95·컷 F1을 계산한다. 이 도구는 공급자를 활성화하거나 G0/G1/G2를 자동 통과시키지 않는다.

[v0.2.1 분석 보조 검증](docs/qa/reports/MEDIA_ANALYSIS_2026-12-12.md): 백엔드 103개, Windows 단위 52개, 360/768/1440px 브라우저 3개 통과. 실제 STT·실상품 수락은 미완료다.

[이전 운영 검증 보고서](docs/qa/reports/OPERATIONS_2026-12-12.md): 백엔드 98개, 3개 화면 크기의 전체 브라우저 흐름·자동 접근성, 웹 유틸리티 6개 검사 통과. 실제 상품 품질·전체 출시 수락은 후속이며 원격 GitHub CI는 미실행이다.

## 실행

Python 3.13~3.14, Node 24, Docker Compose 필요. 저장소 루트 PowerShell 기준:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install uv==0.13.14
.\.venv\Scripts\uv.exe sync --locked
npm ci --ignore-scripts
.\.venv\Scripts\python.exe scripts/bootstrap_local.py
docker compose config --quiet
docker compose up -d --build --wait api redis worker web
```

.env가 이미 있으면 bootstrap은 보존하고 종료한다. 이미 설정했다면 그 단계를 건너뛴다. CRL_POSTGRES_*는 다른 프로젝트의 환경변수와 분리한다. 비밀값을 출력하지 않도록 Compose 설정 검사는 --quiet로 수행한다.

- **작업실: http://127.0.0.1:8011**
- API 문서: http://127.0.0.1:8010/docs
- readiness: http://127.0.0.1:8010/ready
- API/웹 호스트 포트: CRL_API_PORT / CRL_WEB_PORT. 내부 API 포트는 8000.
- 정지: docker compose stop. 데이터 보존 없이 볼륨을 지우는 -v 옵션은 일상 명령에 넣지 않는다.

## 작업실 연결

```powershell
New-Item -ItemType Directory -Force .local | Out-Null
.\.venv\Scripts\commerce-api.exe create-user --name "개발자" --token-file .local/developer.key
```

기존 키 파일은 덮어쓰지 않는다. 이미 발급한 경우 해당 파일을 사용한다. 작업실의 **키 파일 불러오기**에서 .local/developer.key를 선택한 뒤 **작업실 연결**을 누른다. 토큰은 DB에서 digest로, 로컬에서는 제한된 파일 권한으로 보관하며 브라우저 저장소에는 저장하지 않는다.

## 구조

| 위치 | 책임 |
|---|---|
| apps/web/src/ | 작업실 화면·API client·폼·상태 |
| packages/core/commerce_core/ | 공통 DB 모델·설정·revision·작업/비용 정책·provider 계약 |
| services/api/commerce_api/ | HTTP/인증·application use case·파일 검사 |
| services/api/alembic/ | DB migration의 단일 원본 |
| services/worker/commerce_worker/ | outbox·lease·mock/로컬 작업·CPU FFmpeg 렌더/복구 |
| packages/contracts/ | JSON Schema/OpenAPI/TypeScript 생성 계약 |
| infra/ | CPU 기반 Compose·API/web/test 이미지 |
| tests/, scripts/ | unit/integration/e2e 및 재현 도구 |

## 검사

```powershell
.\.venv\Scripts\ruff.exe check services packages/core tests scripts
.\.venv\Scripts\ruff.exe format --check services packages/core tests scripts
.\.venv\Scripts\python.exe scripts/export_contracts.py --check
npm run contracts:check
npm run web:utils
npm run web:build
.\.venv\Scripts\python.exe scripts/evaluate_quality.py tests/fixtures/quality/synthetic_calibration.json --output .local/quality-calibration.json
.\.venv\Scripts\python.exe scripts/provider_preflight.py --trial-plan docs/model-manifest/stt-trial.example.json
docker compose --profile test run --build --rm test-runner
npx playwright install chromium
.\.venv\Scripts\python.exe scripts/run_e2e.py
```

컨테이너 검사는 호스트 FFmpeg 설치에 의존하지 않는다. PostgreSQL은 매 시험의 전용 _test DB 스키마로 격리한다. 브라우저 검사는 실제 로컬 API에 합성 프로젝트를 만들고 종료 시 검증 계정을 철회한다.

[운영 문서](docs/runbooks/LOCAL_DEVELOPMENT.md), [구조 결정](docs/adr/0003-shared-core-and-probe-worker.md), [다음 구현 작업](docs/planning/NEXT_IMPLEMENTATION.md)을 참조한다. 기존 루트 HTML은 초기 검토 자료다.

## 수동 제작 순서

1. 상품·주장 근거와 원본 자료를 등록하고 권리·주장을 직접 확인한다.
2. 대본·편집에서 빈 씬 구성을 만들고, 각 씬의 대본·승인된 원본·근거를 지정한다.
3. 자막을 만들고 문구·시간을 검토한 뒤 편집 내용을 저장한다.
4. 필요하면 승인된 음성/음악을 선택하고 씬으로 타임라인을 만든다. 길이는 15/30초를 정확히 채운다.
5. 검수·내보내기에서 근거·대본을 승인하고 로컬 렌더를 실행한다.
6. 검수용 영상과 기술/음량 경고를 확인하고 최종 승인한 뒤 세 형식의 파일을 내려받는다.

원본은 수정하지 않는다. 편집·권리·근거 변경 후에는 현재 버전으로 다시 승인·렌더한다. 탭을 바꿔도 미저장 초안은 메모리에 유지되지만 새로고침·프로젝트 전환 전에 저장해야 한다. 게시 작업은 수동이다.

## 버전과 운영

현재 제품 버전은 **0.2.3**, DB schema는 **0004_operations**다. Python/Node manifests와 lock, API 버전, 웹 표시, 기본/복원 이미지 태그를 같이 갱신하고 다음 명령으로 검사한다.

```powershell
.\.venv\Scripts\python.exe scripts/check_versions.py
.\.venv\Scripts\python.exe scripts/operate.py status
.\.venv\Scripts\python.exe -m scripts.check_restore
```

마지막 명령은 일관 백업을 만들고 격리된 DB/파일에 복원하여 동일 EDL 재렌더까지 검사한다. 백업 동안 API/worker가 잠시 정지했다가 자동 재개된다. 백업/삭제 원장은 비공개 .local에 보관한다. [운영 절차](docs/runbooks/OPERATIONS.md)와 [변경 기록](CHANGELOG.md)을 따른다. 프로젝트 삭제와 정리 apply는 명시적 운영 명령으로만 수행한다.

## 최적화 검증

[2026-12-12 최적화 결과](docs/qa/reports/OPTIMIZATION_2026-12-12.md)와 [단계 대시보드](docs/stages/reports/s06-optimization.html)를 참조한다. 합성 CER 비교 벤치마크는 `python scripts/benchmark_optimizations.py`로 재현한다.
