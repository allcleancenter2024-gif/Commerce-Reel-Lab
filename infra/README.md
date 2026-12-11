# 비공개 CPU 실행 환경

루트 compose.yaml이 이 폴더를 include한다. 실행 서비스는 web/api/worker/postgres/redis, 초기화는 migrate/storage-init, test profile은 postgres-test/test-runner다.

- migrate가 공통 Python runtime을 한 번 빌드하고 API/worker가 재사용한다.
- PostgreSQL health 이후 단일 migration 성공이 실행 조건이다.
- storage-init이 media_data root 권한만 설정하고 API가 원본을 저장한다.
- API/worker UID 10001, web UID 101, read-only runtime 및 tmpfs.
- 호스트: web 8011, API 8010, DB 55432, test DB 55433. 모두 loopback.
- Redis 호스트 포트는 열지 않는다. 알림이 유실되어도 DB가 기준이다.
- Python/Node/PostgreSQL/Redis/Nginx는 확인한 digest로 고정한다. ffprobe는 Debian ffmpeg 5.1.9 패키지를 실제 설치·검증했다.
- Docker socket과 .env/접근 키는 이미지에 넣지 않는다.

root one-shot은 저장소 디렉터리 소유권 설정에만 사용한다. GPU profile, S3, 전체 백업/복원·개인정보 삭제는 후속이다. 환경 설정은 env.example, 설치·정지·검사는 ../docs/runbooks/LOCAL_DEVELOPMENT.md를 따른다.
