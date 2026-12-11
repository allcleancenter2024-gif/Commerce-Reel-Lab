# Shared Python core

commerce_core.models/settings/database/revisions/jobs/providers를 API와 worker가 공유한다. pyproject.toml의 같은 Python distribution으로 설치하며 core는 FastAPI/React/API package에 의존하지 않는다.

- models: DB 엔터티·FK/unique/check 제약.
- revisions: 소유권·프로젝트 잠금·expected_revision·보수적 단계 무효화.
- jobs: 멱등 등록·예약/정산·취소·수동 조정.
- providers: 공통 7개 동작과 probe-only mock.
- settings/database: 비밀 보호·미구현 모드 거절·engine factory.
- editing: Scene/EDL/caption/전사 계약, 정수 시간·매핑·구간 삭제·SRT.
- workflow: hash snapshot·undo/redo·현재 승인·렌더 등록·export 정책.
- storage: 루트 경계와 원본/산출물 hash 검사.
- errors: HTTP adapter에서 변환할 DomainError.

모델 변경에는 독립적인 Alembic migration을 추가한다. migration에서 변경 가능한 현행 모델을 import하여 테이블을 만들지 않는다. 원장과 감사 기록은 애플리케이션에서 append 방식으로 저장한다.

- backup/maintenance/privacy/capacity/operations: 경계가 제한된 백업·복원, 유지보수, 삭제·정리, 공간 예약·관측.
- telemetry/version: 허용한 필드만 기록하는 로그와 공통 릴리스 번호.
