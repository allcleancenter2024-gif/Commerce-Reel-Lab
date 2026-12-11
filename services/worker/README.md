# Durable worker와 로컬 렌더

commerce_worker.runner가 PostgreSQL 작업/outbox를 기준으로 mock 점검과 local 작업을 실행한다. 실제 외부 생성·STT·TTS 호출은 비활성화되어 있다.

- runner.py: Redis 알림 relay, DB scan, lease·heartbeat·fencing·취소·복구.
- local.py: 빈 씬 템플릿과 snapshot 고정 렌더, 권리·승인·revision 재검사.
- rendering.py: CPU FFmpeg, 한국어 ASS, 음성/음악·ducking, 규격·음량 검사, 검수 프록시와 산출물 hash.

외부/mock submitting의 불확실 결과는 submission_unknown으로 유지하고 자동 재제출하지 않는다. local은 외부 과금 제출이 없어 임대 만료 후 최대 3회 재시작할 수 있다. 비용 원장은 mock/local을 구분하며 local 금액은 0이다.

worker는 API package를 import하지 않는다. commerce_core와 동일 distribution/uv.lock으로 설치한다. UID 10001, read-only root, /tmp 캐시/heartbeat, media_data 공유 볼륨을 사용한다. 원본에는 쓰지 않고 작업/임대별 디렉터리에 출력한다.

루트에서 docker compose up -d --build --wait api redis worker web으로 시작한다. tests/integration/test_jobs.py 및 test_editing.py가 실제 PostgreSQL·FFmpeg 경로를 검사한다. 실제 공급자·장기 저장·삭제/복원 운영은 후속이다.
