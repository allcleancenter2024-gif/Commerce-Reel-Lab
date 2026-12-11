# ADR 0003 — 공통 core·원본 검증·모의 작업 기반

상태: 채택. 기존 계획서/지시서의 P0를 단계적으로 구현한다.

## 책임 분리

commerce_core는 SQLAlchemy 모델·설정·engine factory·revision·작업/비용 규칙·provider protocol을 소유한다. API와 worker가 같은 Python distribution으로 설치하며 worker는 API를 import하지 않는다. API의 기존 import 위치는 호환 re-export로 유지한다. HTTP route는 DTO와 전송을 처리하고 근거/권리 업무는 application/evidence.py로 분리한다.

migration은 services/api/alembic에만 둔다. 0002_backend가 추가 테이블을 생성한다. 공유 이미지의 build는 migrate 서비스가 소유하고 API/worker가 재사용한다.

## 원본과 권리

시그니처와 ffprobe로 PNG/JPEG/WAV/MP4를 검사한다. URL/PDF/playlist import는 없다. subprocess는 인수 배열·프로토콜 제한·timeout을 사용한다. 원본은 서버 UUID 경로에 보존하고 외부에는 asset:UUID만 반환한다.

기본 한도는 파일 50MiB, 미디어 120초, 4천만 픽셀, 프로젝트 저장 1GiB, API 프로세스당 동시 원본 검사 2개다. Form parser 이전에 전체 body 및 파일/필드 수를 제한한다.

등록 자료는 pending이며 별도의 사람 검토로 approved/revoked가 된다. 모든 변경은 프로젝트 행 잠금 후 expected_revision을 검사하고 revision 증가·상태 draft 복귀·감사 기록을 한 트랜잭션으로 저장한다. 원본 hash는 변경하지 않는다.

파일과 DB는 단일 원자 트랜잭션이 아니므로 실패 전에 만든 파일을 정리하되 DB commit 결과가 불확실한 경우 원본을 보존한다. 고아 파일 조정·개인정보 삭제·일관 백업/복원은 F16 후속이다.

## 작업과 비용

실제 생성 대신 provider_probe만 허용한다. MockProvider는 공통 capabilities/estimate/submit/poll/cancel/normalize/healthcheck를 제공한다. live 생성·렌더는 DTO와 설정에서 거절한다. 비용 원장과 응답은 mock임을 표시한다.

프로젝트 행 잠금으로 중복 요청·예약 잔액·동시 작업 3개 상한을 직렬화한다. job·reserve 원장·outbox를 같은 DB transaction으로 저장한다. 정산·취소·수동 조정은 project→job 순서로 잠근다. 예약과 확정은 별도로 표시하고 불확실 예약은 예약 총액에 포함한다.

Redis는 알림이고 DB가 상태의 기준이다. 알림 유실/중복은 DB scan과 job lease로 복구한다. 제출 전에 submitting을 영속화하고 operation_id 저장 전 종료/응답 유실은 submission_unknown으로 전환한다. 예약을 유지하며 다른 request_key로 우회하는 새 제출도 막는다.

429/5xx 중 미수락이 확인된 거절만 backoff+jitter로 최대 총 3회 제출한다. 400은 반복하지 않는다. 이미 저장된 operation은 재제출 없이 poll한다. 만료된 lease는 heartbeat로 부활할 수 없고 token/만료 검사로 오래된 실행자의 결과 저장을 막는다. 불확실 상태의 수동 정리는 actor·근거·사유를 기록하며 실패/취소만 허용한다.

## UI와 운영

React/Vite, 한국어 로컬 산세리프, 동일 origin의 /api reverse proxy를 사용한다. 키는 메모리에만 보관한다. 조회 cleanup·Blob URL 해제·폼 초안 보존·모달 focus 복귀를 적용한다.

API/worker UID 10001, web UID 101로 실행한다. 저장소 root 디렉터리 권한 초기화만 root one-shot 작업으로 분리한다. runtime은 read-only filesystem과 tmpfs를 사용한다.

## 근거

- [FastAPI body/form limits](https://fastapi.tiangolo.com/advanced/request-body-limits/)
- [FastAPI UploadFile](https://fastapi.tiangolo.com/tutorial/request-files/)
- [ffprobe documentation](https://ffmpeg.org/ffprobe.html)
- [React effect cleanup](https://react.dev/reference/react/useEffect)

현재 검증은 합성 자료·mock 계약에 한정하며 실제 모델/과금/상품 품질을 입증하지 않는다.
