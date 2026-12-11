# 로컬 편집 분석 보조 — v0.2.1

## 작업실

1. 원본 자료에서 WAV/MP4를 올리고 실제 이용 권리를 검토·승인한다.
2. 해당 자료의 `무음·장면 후보 분석`을 누른다. 작업 큐에서 실행되며 동일 revision의 동일 요청은 재사용한다.
3. 완료 후 원본 자료에 원본 기준 정수 ms의 무음·장면 후보가 표시된다. 미리보기는 현재 분석의 저해상도 프록시를 사용한다.
4. 실제 음성을 듣고 삭제할 무음만 선택한다. `선택한 무음 구간 삭제`는 voice 트랙, 없으면 video 트랙에서 원본 시간을 EDL 시간으로 매핑한다. 겹친 구간은 병합하고 뒤에서부터 전체 트랙을 함께 자른다.
5. 기존 undo/redo로 되돌릴 수 있다. 삭제 후 목표 길이를 다시 맞추고 현재 revision을 승인·렌더한다. 미저장 편집 초안은 먼저 저장한다.

장면 전환 후보는 검토용이며 자동 컷으로 적용하지 않는다. 분석 자체는 원본·프로젝트 revision·승인을 바꾸지 않는다. 실제 STT·음성 생성은 연결하지 않았다.

## API

- `POST /projects/{project_id}/assets/{asset_id}/analysis`: `{"expected_revision": 1}`, 202 JobRead.
- `GET /jobs/{job_id}`: result에 silence, scene_cuts_ms, source_hash, 분석 stream 구분, 상대경로 파생본 hash가 있다.
- `GET /projects/{project_id}/analysis/{job_id}/files/proxy`: 소유자·현재 revision·권리·원본/파생본 hash 확인 후 MP4 또는 M4A.
- `GET /projects/{project_id}/analysis/{job_id}/files/thumbnail`: 영상의 JPEG. 음성은 404.
- `POST /projects/{project_id}/analysis/{job_id}/apply-silence`: `{"expected_revision": 1, "indices": [0]}`. 성공한 현재 분석에서 선택한 후보만 적용한다.

## 실행·보존 정책

외부 API·추가 모델·추가 라이브러리는 사용하지 않는다. 기존 FFmpeg, DB outbox, lease/heartbeat/fencing, 취소, 로컬 재시도, CPU advisory lock, 저장 공간 예약·시간/공간 상한을 재사용한다. 분석 과금은 0이며 CPU·저장 비용은 포함하지 않는다.

무음 기본값은 -35dB·500ms, 장면 threshold는 0.3이다. 각 후보 목록은 최대 1000개이며 한 번에 무음 후보 최대 100개를 선택할 수 있다. 프록시는 최대 변 640px, 영상 썸네일은 최대 변 320px이며 음성 프록시는 AAC/M4A다. 합성 자료 기술 검증을 실자료 품질로 해석하지 않는다.

파생본은 기존 renders/job/lease 디렉터리에 저장된다. 완료한 분석의 파일은 고아 정리에서 보호되고, 프로젝트 삭제와 DB+파일 백업에 포함된다. 실패·만료 lease의 산출물은 기존 24시간 유예 후 정리 대상이다. 이전 revision의 분석 파일은 HTTP 조회를 차단하지만 프로젝트 삭제까지 보존된다.

DB schema는 0004_operations 그대로이며 migration은 없다. 제품·API·웹·manifest·lock·이미지 태그는 0.2.1이다.
