# ADR 0002 — 첫 API 구현 단위

상태: 채택 / 범위: F03~F05의 프로젝트 생성·조회 기반.

## 결정

- Python 3.13~3.14, FastAPI, SQLAlchemy 2, Alembic, psycopg 3를 사용한다. 실행 의존성은 uv.lock으로, 계약 생성 도구는 package-lock.json으로 고정한다.
- 로컬·비공개 API 인증은 CLI로 발급하는 256bit 난수 Bearer 토큰을 사용한다. DB에는 SHA256 digest만 저장하며 원문은 ACL 제한된 로컬 파일에 보관한다. 공개 회원가입·로그인 UI·브라우저 세션·역할 관리는 후속 작업이다.
- 프로젝트 owner는 인증된 사용자 ID다. 요청의 owner/status/revision 필드는 거절한다. 소유자가 다른 ID와 존재하지 않는 ID는 동일한 404를 반환한다.
- 초기 지원 locale은 ko-KR/en-US, currency는 KRW/USD/EUR/JPY다. 프로젝트 생성 금액은 JSON/TypeScript 정수 정밀도를 위해 0~9007199254740991 최소 통화 단위로 제한한다. 환산 기능은 없다.
- 첫 계약은 Pydantic 모델 → JSON Schema/OpenAPI → TypeScript 순으로 생성하고 재생성 차이를 검사한다. 문서의 JSON Schema 중심 계약 구성을 이 방식으로 구체화한다. 아직 구현하지 않은 엔터티는 생성 계약에 포함하지 않는다.
- API와 worker의 공유 Python 패키지는 작업 큐 구현 시 확정한다. 현재 worker SDK 또는 실행 프로세스는 없다.
- migrate 서비스 성공 후 API를 시작한다. PostgreSQL/Redis/Python 이미지는 검증한 digest로 고정한다.
- 호스트 API 기본 포트는 8010이다. 기존 8000 포트를 점유한 프로그램은 변경하지 않는다.
- live 공급자/P1/production 모드는 현재 서버 설정에서 거절한다. mock 설정은 실제 mock 생성 기능 구현을 뜻하지 않는다.

## 결과와 제한

PostgreSQL 실제 연결·테스트·프로젝트 수직 기능을 우선 확보한다. 세션 만료/토큰 회전 UI/공개 TLS 배포/사용자 역할/미디어 업로드·렌더는 구현 전이다. 사용자 접근 철회는 CLI revoke-user로 수행하며 token 파일 삭제만으로는 철회되지 않는다. 실연결 승인 원장과 G0/G1/G2 결과는 별도다.

## 기술 근거

- [FastAPI dependency cleanup](https://fastapi.tiangolo.com/tutorial/dependencies/dependencies-with-yield/)
- [Alembic tutorial](https://alembic.sqlalchemy.org/en/latest/tutorial.html)
- [Compose startup order](https://docs.docker.com/compose/how-tos/startup-order/)

공식 문서 확인과 로컬 실행 검증을 병행했다. 공급자 요금·모델 종료 일정은 이 작업에서 검증하지 않았다.
