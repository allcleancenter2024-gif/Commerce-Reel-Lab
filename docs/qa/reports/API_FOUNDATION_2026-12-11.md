# API 기반 구현 검증 — 2026-12-11

## 범위·결론

F03~F05 중 첫 API 수직 기능을 구현하고 검증했다. 인증된 프로젝트 생성·조회·소유권 차단과 PostgreSQL migration이 대상이다. 제품 MVP 전체 완료 또는 G0/G1/G2 통과를 의미하지 않는다.

원본 Development_Plan_v2.md, Development_Instructions_v2.md 및 AGENTS.md는 수정하지 않았다. Git 저장소가 아니므로 commit 대신 [소스 SHA256 원장](API_FOUNDATION_SOURCE_SHA256.json)을 남긴다.

## 환경

| 항목 | 확인 결과 |
|---|---|
| 호스트 | Windows / Python 3.14.5 / Node 24.16.0 |
| Docker Engine | 29.9.3 |
| 컨테이너 Python | 3.14.11 |
| DB | PostgreSQL 17.12 |
| 캐시 | Redis 7.4.12; 앱 작업 큐는 미연결 |
| API | FastAPI 0.167.0 / SQLAlchemy 2.0.59 / Alembic 1.20.1 |
| 호스트 주소 | 127.0.0.1:8010 |
| 컨테이너 사용자 | uid=10001, gid=10001 |
| 의존성 | uv.lock / package-lock.json |
| 공급자 호출·비용 | 0회; 실제 공급자 검증 아님 |

## 실행·결과

| 검사 | 명령 또는 절차 | 결과 |
|---|---|---|
| Python 잠금 | uv lock --check | 41개 패키지 resolve 일치 |
| Node 재설치 | npm ci --ignore-scripts | 성공; 설치 시 audit 0 vulnerabilities |
| 린트 | ruff check services tests scripts | 통과 |
| 포맷 | ruff format --check services tests scripts | 통과 |
| API 계약 | python scripts/export_contracts.py --check | JSON Schema/OpenAPI 일치 |
| TypeScript 계약 | npm run contracts:check | 생성 타입 일치 |
| 테스트 | python scripts/run_tests.py -q --tb=short | **28 passed**, skip 0 |
| Compose 설정 | docker compose config --quiet | 통과; 비밀 출력 없음 |
| 컨테이너 기동 | docker compose up -d --build --wait api redis | API/DB/Redis healthy; migration exit 0 |
| HTTP·재시작 | python scripts/smoke_api.py | 6개 검사 통과 |

28개 중 unit 19개, 실제 PostgreSQL integration 9개다. 전용 _test DB에 매번 고유 스키마를 생성하고 해당 스키마만 정리한다. Python/DB/Redis 이미지는 확인한 digest로 고정했다.

HTTP 6개 검사: 미인증 401, 생성·조회 201/200, 타 사용자 상세 404, 타 사용자 목록 격리, API/DB 재시작 후 같은 데이터 유지, 사용자 철회 후 즉시 401. 합성 데이터만 사용하며 검증 계정은 종료 시 철회한다.

## 확인한 동작

- 소유자는 인증 토큰의 사용자 ID로 저장하고 요청의 owner/status/revision은 거절한다.
- 15/30초와 금액·locale/currency 제약을 검증한다. DB에서도 길이·금액 등의 제약을 적용한다.
- DB에는 토큰 digest만 보관하며 발급 파일 ACL을 제한한다. 같은 파일을 덮어쓰지 않는다.
- migration downgrade→upgrade 및 모델/DB metadata 일치를 확인한다.
- 오류 응답에 원문 입력·SQL·DB 비밀을 노출하지 않고 request_id를 제공한다.
- live/P1/production 설정은 거절한다.

## 발견·수정 사항

1. 환경변수의 false 문자열을 bool로 파싱한 뒤 미구현 기능 활성화를 거절하도록 수정했다.
2. 시스템 pytest 임시 폴더 접근 제한을 피하도록 .local/test-runs 아래 고유 폴더를 사용한다.
3. 기존 8000 포트 점유를 건드리지 않고 8010을 기본으로 사용한다.
4. 기존 전역 POSTGRES_PASSWORD 충돌을 CRL_POSTGRES_*로 분리했다. 기존 로컬 DB의 자격증명을 일치시키고 데이터를 보존했다.
5. FastAPI/Starlette의 현재 TestClient에 맞춰 httpx2를 사용한다.

## 제한·다음 작업

web/worker/업로드/권리·주장/작업 큐/비용/EDL/STT/TTS/렌더/검수·export는 미구현이다. FFmpeg·GPU·실제 상품·실제 모델·가격·권리도 미검증이다. 따라서 T10 일부에 대한 증거만 확보했고 T01~T13 전체 수락 및 T12의 파일 백업·복원 시험은 완료하지 않았다.

GitHub Actions 워크플로 파일은 작성했지만 원격 CI는 실행하지 않았다. 공개 서비스용 인증·TLS·세션 관리도 범위 밖이다. 다음 작업은 F06 업로드/권리와 F07/F08의 작업·비용 기반이다.
