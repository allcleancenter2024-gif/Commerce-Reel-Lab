# 로컬 개발 및 운영

## 1. 실행 환경

Windows/Python 3.14.5/Node 24.16.0/Docker 29.9.3에서 검증했다. Intel i5-14400 10코어/16스레드, RAM 31.8GiB. GPU는 탐지만 했으며 로컬 모델·가속은 미검증이다.

컨테이너 Python 3.14.11, PostgreSQL 17.12, Redis 7.4.12, ffprobe 5.1.9를 사용한다. 호스트 ffprobe 설치 없이 test-runner에서 실제 프로브를 검사한다.

## 2. 최초 기동

저장소 루트 PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install uv==0.13.14
.\.venv\Scripts\uv.exe sync --locked
npm ci --ignore-scripts
.\.venv\Scripts\python.exe scripts/bootstrap_local.py
docker compose config --quiet
docker compose up -d --build --wait api redis worker web
```

.env가 이미 있으면 bootstrap을 건너뛴다. bootstrap은 기존 파일을 덮어쓰지 않는다. 프로젝트 전용 CRL_POSTGRES_*와 호스트 DATABASE_URL을 일치시킨다. 이미 초기화된 DB 비밀번호는 환경변수만 바꿔도 갱신되지 않는다. 볼륨 삭제 대신 현재 자격증명으로 명시적으로 변경한다.

- 작업실 http://127.0.0.1:8011
- API 문서 http://127.0.0.1:8010/docs
- readiness http://127.0.0.1:8010/ready
- CRL_API_PORT/CRL_WEB_PORT로 호스트 포트 변경 가능.
- DB 55432, test DB 55433은 loopback. Redis는 외부 포트 미노출.
- 공통 runtime은 migrate가 한 번 빌드한다. migrate 성공 후 API/worker 실행.
- API/worker UID 10001, web UID 101. media_data 권한 초기화만 root one-shot.

정지: docker compose stop. 제거: docker compose down. 데이터 보존이 필요하므로 일상 명령에 -v를 넣지 않는다. GPU/S3 profile은 후속이다.

## 3. 사용자와 작업실

```powershell
New-Item -ItemType Directory -Force .local | Out-Null
.\.venv\Scripts\commerce-api.exe create-user --name "개발자" --token-file .local/developer.key
```

기존 키가 있으면 해당 파일을 사용한다. 작업실에서 키 파일 불러오기 → .local/developer.key → 작업실 연결 순서로 진행한다. 발급 명령은 사용자 ID만 표시한다. Windows는 현재 사용자/SYSTEM ACL, Unix는 0600을 적용한다. 키는 브라우저 storage/URL에 넣지 않는다.

```powershell
.\.venv\Scripts\commerce-api.exe revoke-user --user-id <사용자-UUID>
```

철회는 즉시 반영된다. 키 파일 삭제만으로는 접근이 철회되지 않는다. 공개 회원가입/만료 세션/역할/production 모드는 구현 전이다.

## 4. 원본·권리

PNG/JPEG/WAV/MP4, 파일 50MiB, 영상·음성 120초, 4천만 픽셀, 프로젝트 1GiB가 기본 상한이다. API 프로세스당 동시 검사 2개다. source와 rights_basis가 필요하며 등록은 pending이다.

이용 권리를 별도 승인해야 미리보기가 열린다. 철회하면 새 다운로드를 차단한다. 원본 hash 변조 시 열기를 거절한다. source/동의 참조는 기록만 하며 URL을 자동으로 가져오지 않는다.

## 5. 모의 작업·복구

provider_probe는 mock이다. storyboard_template/render는 local이며 예약·확정 금액 0이다. 실제 유료 공급자는 비활성화되어 있다. 프로젝트마다 진행 작업 3개까지 허용하고 budget-reserved-actual 범위에서 예약한다.

외부/mock 작업은 submitting에서 응답 유실 또는 lease 만료 시 submission_unknown으로 전환한다. 원장 예약을 유지하고 새 제출을 막는다. 결과 확인 후 작업 화면에서 확인 근거·사유·모의 비용을 기록해 실패/취소로 정리한다. 이 기능은 실제 공급자 과금 검증이 아니다.

Redis는 알림이고 DB가 기준이다. Redis 유실/중복 후 DB scan/outbox로 회복한다. operation_id가 저장된 작업은 submit 없이 poll한다. 모든 예약비를 일괄 해제하거나 unknown을 강제로 queued로 되돌리지 않는다.

## 6. 검사

```powershell
.\.venv\Scripts\ruff.exe check services packages/core tests scripts
.\.venv\Scripts\ruff.exe format --check services packages/core tests scripts
.\.venv\Scripts\python.exe scripts/export_contracts.py --check
npm run contracts:check
npm run web:utils
npm run web:build
docker compose --profile test run --build --rm test-runner
npx playwright install chromium
.\.venv\Scripts\python.exe scripts/run_e2e.py
```

계약 변경: export_contracts.py를 --check 없이 실행한 뒤 npm run contracts:generate.
호스트 백엔드 검사는 ffprobe 설치 후 scripts/run_tests.py -q. integration은 전용 _test DB의 새 스키마만 사용한다.

브라우저 검사는 실제 로컬 API에 합성 계정·프로젝트·자료를 만들고 계정을 철회한다. 합성 기록/파일은 남고 .local 검증 키는 커밋하지 않는다. 트레이스/영상 기록은 꺼져 있다. 스크린샷은 docs/qa/reports/screenshots에 저장한다.

## 7. 후속 운영

v0.2.0에서 삭제·고아 정리·로그/상태·일관 백업·격리 복원을 구현했다. 명령과 보존 정책은 OPERATIONS.md를 따른다. 실제 공급자 비용 조정·별도 매체 복구·운영 전환은 후속 검증이다. 현재 DB/API 재시작 확인은 T12의 전체 미디어 복원 시험을 대신하지 않는다.

백업은 DB dump·원본/파생물·export hash·manifest·소스 버전을 함께 보관하고 별도 환경에서 재열기·동일 EDL 재렌더를 검사해야 한다. 삭제된 자료가 복원 후 다시 노출되지 않는 정책도 구현한다.


## 수동 편집·렌더

대본·편집에서 씬·자막을 저장하고 타임라인을 만든다. 시간 단위는 정수 ms다. 업로드 음성을 선택하지 않으면 무음으로 렌더되며, 글로 입력한 내레이션이 자동 발화되지 않는다. 수동 전사 단어는 원본 시간으로 기록한다.

검수·내보내기에서 현재 버전의 근거/대본 승인 후 렌더한다. 270×480 검수 프록시로 내용을 확인하고 QA/최종 승인을 마친 뒤 MP4/SRT/TXT를 받는다. 변경 시 이전 승인·다운로드는 무효화된다.

worker에도 media_data를 연결하며 UID 10001을 사용한다. FFmpeg/Noto CJK는 컨테이너에 포함된다. 호스트 직접 검사에는 ffmpeg·ffprobe·한국어 글꼴이 필요하다. 로컬 lease 만료는 최대 3회 재시작하며 submission_unknown으로 과금을 추정하지 않는다. 실패 로그는 임대별 저장소 내부에 있고 API에 경로/원문 로그를 노출하지 않는다.
