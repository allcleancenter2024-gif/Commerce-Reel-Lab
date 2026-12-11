# ADR 0004: 수동 편집 스냅샷과 로컬 렌더

- 상태: 구현·합성 자료 검증
- 기준: Development_Instructions_v2.md §3~7, T02/T03/T06~T11
- 범위: F10/F12/F13/F15의 수동·로컬 경로. 실제 STT/TTS/생성 공급자는 미연결.

## 데이터와 동시성

Scene·EDL·caption·수동 transcript를 하나의 EditingDocument로 원자적으로 검증한다. 시간은 정수 ms의 [in,out)이며 속도 변경은 지원하지 않는다. 같은 트랙의 겹침, 범위 초과, 타 프로젝트 참조를 거절한다.

DocumentSnapshot은 내용 hash·부모·revision을 보관하고 DocumentHead가 현재 내용 및 undo/redo 스택을 가리킨다. undo/redo도 과거 revision을 되살리지 않고 새 revision을 만든다. 새 편집은 redo를 지운다. 저장된 원본 단어 ID의 asset/time은 삭제 후 재사용해도 변경할 수 없다. 전사 문자열과 자막 문자열은 별개다.

원본 시간 구간을 voice 트랙, 없으면 video 트랙으로 매핑하여 모든 트랙의 해당 출력 구간을 삭제한다. 원본 단어 시간은 보존하고 잘린 자막에는 검토 표시를 남긴다. 목표 15/30초를 벗어난 편집 초안은 저장할 수 있지만 렌더 승인은 거절한다.

## 작업과 승인

로컬 빈 템플릿과 FFmpeg 렌더는 provider=local, 금액 0의 outbox/lease 작업이다. 이는 인프라 비용 0이라는 의미가 아니다. 외부 제출이 없는 로컬 작업은 임대 만료 후 최대 3회 안전하게 재시작한다. 외부/mock 제출 불확실은 기존 submission_unknown 정책을 유지한다.

렌더는 저장된 snapshot을 고정한다. 완료 시 lease token·프로젝트·권리·원본 hash를 재검사한다. 편집 중 완성된 결과는 과거 revision으로 남고 현재 결과로 승격하지 않는다. 프로젝트→작업 순서로 잠근다.

facts_verified → storyboard_approved → qa_passed → export_approved를 사람 체크로 기록한다. QA와 최종 승인은 렌더 job에 결합한다. 모든 내용·권리·근거 변경은 승인을 무효화한다. export 등록과 각 다운로드에서 소유권·현재 revision·승인·권리·파일 hash를 다시 검사한다.

## 미디어

CPU FFmpeg로 1080×1920, 30fps, H.264, yuv420p, SAR 1:1, AAC stereo/48kHz를 만든다. 이미지 또는 영상은 중앙 crop이며, 원본 파일은 쓰지 않는다. 허가된 업로드 음성을 타임라인에 배치하고 배경 음악에 ducking·음량 정규화를 적용한다. 내레이션 텍스트는 TTS가 아니다.

한국어 ASS에는 컨테이너의 Noto Sans CJK KR을 사용한다. 제어 문자열을 거절하며 셸을 호출하지 않는다. SRT/TXT는 별도 산출물이다. 기술 검사와 LUFS/true peak를 보관하되 무음은 null·명시적 경고로 기록한다. 기술 통과는 상품·자막·음성 품질의 사람 승인을 대신하지 않는다.

미리보기는 REVIEW ONLY 표시가 있는 270×480 프록시다. Full HD 파일은 최종 승인 후만 제공한다. 임대별 작업 디렉터리를 사용하며 성공한 중간 MP4는 정리한다.

참고: [FFmpeg filters](https://ffmpeg.org/ffmpeg-filters.html), [formats](https://ffmpeg.org/ffmpeg-formats.html), [protocols](https://ffmpeg.org/ffmpeg-protocols.html). 설치 버전은 컨테이너에서 확인하며 최신 문서 기능을 모두 지원한다고 가정하지 않는다.

## 제한과 후속

실제 SKU 5개·20편 수락, STT CER/싱크/컷 F1, 공급자 권리·과금, 화면 낭독기, 백업·복원·삭제/보존·고아 파일 정리는 미완료다. 출력 보존량과 장시간 처리의 운영 상한, 동시 렌더 성능은 F16에서 확정한다. 많은 전사 revision의 확장에는 별도 불변 word 저장소가 필요하다. 현재 원본·편집 계약의 권위는 생성 OpenAPI/JSON Schema이며 기본 문서를 수정하지 않는다.
