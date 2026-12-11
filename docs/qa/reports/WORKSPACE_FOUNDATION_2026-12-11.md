# 작업실·근거·원본·작업 기반 검증 — 2026-12-11

## 결론과 범위

프로젝트 기반에 원본 등록/권리 검토, 상품/주장, mock 작업/비용, React 작업실을 추가했다. 백엔드 **54개**, 브라우저 **3개 화면 크기 흐름**, 웹 유틸리티 **6개 검사**가 통과했다. 이는 G0/G1/G2 또는 전체 MVP 완료를 뜻하지 않는다.

계획서·구현 지시서·AGENTS.md는 보존했다. 소스 snapshot은 [SHA256 원장](WORKSPACE_FOUNDATION_SOURCE_SHA256.json)에 기록한다. 이전 API 기반 보고서는 해당 시점의 역사적 기록으로 유지한다.

## 환경과 검증 방법

Windows / Python 3.14.5 / Node 24.16.0 / Docker 29.9.3.
CPU Intel i5-14400, 10코어/16스레드, RAM 31.8GiB. Quadro P620·UHD 730을 탐지했지만 GPU 가속·로컬 모델 적합성은 검증하지 않았다.
컨테이너: Python 3.14.11, PostgreSQL 17.12, Redis 7.4.12, ffprobe 5.1.9-0+deb12u1.
API/worker UID 10001, web UID 101. 원본 볼륨 권한 초기화는 root one-shot이다.

| 검사 | 명령·방법 | 결과 |
|---|---|---|
| 백엔드 | docker compose --profile test run --build --rm test-runner | 54 passed, skip 0 |
| Python 품질 | ruff check / ruff format --check services packages/core tests scripts | 통과 |
| API 계약 | scripts/export_contracts.py --check | JSON Schema/OpenAPI 일치 |
| TS 계약 | npm run contracts:check | 생성 타입 일치 |
| 웹 유틸 | npm run web:utils | 6개 통과; 최대 안전 정수의 cent 표시·오류 비밀 비노출 포함 |
| 빌드 | npm run web:build | TypeScript와 Vite production build 성공 |
| 브라우저 | scripts/run_e2e.py | 360/768/1440px 각각 실제 흐름 통과 |
| 기본 접근성 | axe WCAG 2 A/AA 및 2.1 AA 태그, 키보드 Escape·focus 복귀 | 검사 대상 위반 0 |
| Compose | config --quiet / up --build --wait | API/DB/Redis/worker/web healthy; migration 0002_backend |
| 설치 잠금 | uv.lock / package-lock.json | 실제 설치·컨테이너 빌드 확인 |

백엔드는 unit 19개와 실제 PostgreSQL integration 35개다. 각 integration test마다 전용 _test DB의 새 스키마를 생성하고 그 스키마만 정리한다. 파일/프로브는 mock으로 대체하지 않고 실제 ffprobe와 합성 WAV/PNG/JPEG/MP4를 사용한다.

## 확인한 동작

- 소유권·권한, revision 충돌, 사용자 철회, 입력 제약과 DB migration/metadata 일치.
- 위조 MIME·경로 탈출 파일명·playlist·깨진 미디어 거절. Windows multipart basename 정규화 후에도 저장 경로는 서버 UUID만 사용.
- 파일 크기/길이/프로젝트 저장량/업로드 동시성 상한, 실패 파일 정리, SHA256 불변·변조 검출.
- pending 권리의 미리보기 차단, 사람 승인 후 열기, 철회 후 새 다운로드 차단.
- claim은 draft로 생성, 사람 검토 후 승인/철회, 타 프로젝트 상품 참조 차단.
- 같은 요청 및 동시 중복의 job/outbox/reserve 중복 없음. 동시 70+70 예약은 예산 100을 초과하지 않음.
- queued 취소와 submitted 취소 확인 시 비용 처리 분리. 예약·확정·불확실 예약 원장 유지.
- mock 400 즉시 실패, 미수락 429/503 최대 총 3회 제출, 제출 응답 유실·제출 중 lease 만료의 자동 재제출 없음.
- Redis 장애 후 outbox 재알림, 저장된 operation의 poll 복구, stale lease heartbeat/결과 저장 거절.
- 실제 브라우저에서 연결→프로젝트→상품/claim→검토→WAV 등록/권리→미리보기→mock 성공→불확실 결과 정리.
- 브라우저 storage에 키 미저장, 새로고침 시 연결 해제, JS pageerror 없음.

## 자동 수정·구조 개선

업무 로직을 route에서 application으로 이동했다. API/worker의 모델·설정·engine·작업 정책을 core로 공통화했고 worker의 API import를 제거했다. 공통 이미지는 migrate 한 곳에서 빌드한다.

발견한 브라우저 명암 부족과 모달 focus 복귀를 수정하고 재검증했다. 읽기 전용 미리보기가 저장·전체 새로고침을 일으키지 않도록 분리했다. 큰 금액 표시의 float 나눗셈을 BigInt/Intl parts로 교체했다. Windows 명령 길이·테스트 임시 폴더·환경변수 충돌 문제는 저장 분할과 프로젝트 전용 경로/CRL_ 설정으로 해결했다.

## 화면 증거

- [데스크톱 상품·근거](screenshots/EVIDENCE-1440.png)
- [태블릿 상품·근거](screenshots/EVIDENCE-768.png)
- [모바일 상품·근거](screenshots/EVIDENCE-360.png)
- [데스크톱 작업·비용](screenshots/WORKSPACE-1440.png)
- [태블릿 작업·비용](screenshots/WORKSPACE-768.png)
- [모바일 작업·비용](screenshots/WORKSPACE-360.png)

화면·접근성은 로그인, 상품/근거, 원본, 작업/비용을 대상으로 한다. 수동 screen reader 전체 검수나 WCAG 완전 준수를 인증한 결과는 아니다.

## 남은 작업과 제한

실제 공급자·5 SKU·20편·한국어 정답 전사·STT/TTS·대본·EDL·렌더·최종 승인/export·삭제/백업 복원은 미완료다. G0/G1/G2 미통과이며 실제 과금은 0회다. UI/API의 작업은 provider_probe만 허용하고 결과/비용에 mock을 표시한다.

불확실 비용 수동 조정은 모의 원장 정리이며 실제 공급자의 과금 증빙 검증을 대체하지 않는다. DB commit 불확실 시 원본 보존으로 남을 수 있는 고아 파일의 조정은 F16에서 구현한다. 현재 화면은 최신 프로젝트/작업 100개를 표시하며 검색·추가 탐색은 후속이다.

브라우저 검증은 합성 계정·상품·자료를 사용했고 계정은 종료 시 철회한다. 합성 기록과 미디어가 해당 검증 프로젝트 아래 남아 있다. Git 저장소/원격 CI 실행은 아직 없다. [다음 구현 순서](../../planning/NEXT_IMPLEMENTATION.md)를 따른다.
