# 검증 구성

현재 unit 49개와 실제 PostgreSQL integration 49개, 총 98개가 통과했다. 실제 FFmpeg/ffprobe fixture를 사용하며 SQLite로 대체하지 않는다.

- unit/: 입력/설정/개인 설정 생성·덮어쓰기 방지.
- integration/: 소유권·migration·권리/원본·claim·동시 예약/멱등성·worker 복구·편집 이력·실제 15/30초 렌더·승인/export 차단.
- e2e/workspace.spec.ts: 360/768/1440px 실제 작업실 흐름, 기본 axe·키보드·메모리 인증 검사.
- scripts/test_web_utils.mjs: 정밀 금액 표시·오류 비밀 비노출 6개 검사.

전체 백엔드는 docker compose --profile test run --build --rm test-runner로 실행한다. 각 테스트는 _test DB 안의 새 UUID 스키마와 전용 임시 저장소를 사용한다. 기존 DB를 초기화하지 않는다. 호스트 실행은 ffprobe 설치 후 scripts/run_tests.py -q를 사용한다.

브라우저는 실행 중인 로컬 서비스에서 scripts/run_e2e.py로 실행한다. 합성 계정/프로젝트/자료를 만들고 계정을 철회한다. 트레이스·영상에 접근 키를 남기지 않도록 해당 기록을 끈다. 화면 증거는 docs/qa/reports/screenshots에 저장한다.

이는 실제 5 SKU·20편의 수락 시험이나 한국어 STT/실상품의 최종 품질을 대신하지 않는다. T01~T13 전체 상태는 docs/qa/ACCEPTANCE_MATRIX.md를 참조한다.

운영 검사에는 아카이브 경로/링크/해시/확장 상한, 삭제 원장 유실·정리 경계, 유지보수, 공간 예약, 실제 FFmpeg 시간/공간 중단, 로컬 예외, 삭제/복원 재렌더가 포함된다. python -m scripts.check_restore로 실제 Compose DB dump와 격리 볼륨 복원을 추가 검증한다.
