# API 모듈

프로젝트·상품·claim·원본·권리·편집 snapshot·승인·작업/비용·export을 처리하는 FastAPI API다.

| 위치 | 책임 |
|---|---|
| commerce_api/main.py | 앱 factory, lifespan, body/form 상한, health/readiness |
| routes/ | 인증 주체·DTO·HTTP 응답; 업무 규칙은 application/core 호출 |
| application/projects.py, evidence.py | 프로젝트·근거·권리 use case, 원본/DB 수명 관리 |
| media.py | 시그니처·크기·ffprobe·원본 hash/서버 경로 |
| schemas.py, evidence_schemas.py, job_schemas.py, workflow_schemas.py | 입력·출력 계약 원본 |
| security/ | Bearer digest 인증, 비밀 파일 권한 |
| cli.py | create-user / revoke-user |
| alembic/versions/ | 0001_projects, 0002_backend, 0003_editing, 0004_operations |
| packages/core/commerce_core/ | 공통 모델·설정·DB factory·작업/비용 정책 |

레거시 persistence.models와 settings는 core로 re-export한다. core/worker는 API에 의존하지 않는다.

루트 README의 Compose 절차를 따른다. 호스트 직접 실행은 ffprobe를 설치하고 API 포트를 비운 뒤 uvicorn commerce_api.main:create_app --factory --host 127.0.0.1 --port 8010을 사용한다. migration은 alembic -c services/api/alembic.ini upgrade head.

현재 실행 가능한 계약은 ../../packages/contracts/openapi.json이며 전체 목표는 ../../docs/specs/DATA_API_CONTRACT.md다. jobs는 provider_probe/mock 및 render/local을 허용한다. storyboard POST의 빈 구성도 local job이다. 외부 생성/STT/TTS는 미연결이며, 수동 편집·로컬 렌더·단계 승인·export 계약은 OpenAPI를 따른다.
