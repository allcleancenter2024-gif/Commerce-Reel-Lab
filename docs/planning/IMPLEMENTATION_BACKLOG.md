# 개발 작업표

현재 상태: v0.2.2에서 G0 준비 점검·품질 측정 도구와 분석 core 분리를 추가했다. 실제 공급자 시험은 프로젝트 자격증명·검증 자료 부재로 차단 상태다. v0.2.1에서 F11의 로컬 무음·장면 후보, 프록시·썸네일, 선택 무음 삭제를 추가했다. 실제 STT·한국어 및 컷 품질 수락은 미완료다. 기반 작업에 F10/F12/F13/F15의 수동·로컬 경로를 구현했다. 수동 씬/자막/EDL/전사·snapshot·undo/redo, 실제 FFmpeg 렌더와 단계 승인·다운로드가 동작한다. 백엔드 122개 및 3개 화면 크기의 전체 브라우저 흐름을 검증했다. 실제 공급자·STT/TTS·실상품 품질 수락은 미완료다. v0.2.0에서 F16 로컬 운영 보호를 추가했다.

증거: [운영 검증 보고서](../qa/reports/OPERATIONS_2026-12-12.md). 다음 순서는 [NEXT_IMPLEMENTATION.md](NEXT_IMPLEMENTATION.md)다. 기간은 원문 가정이며 완료 일정을 실측으로 오인하지 않는다.


| ID | 시기·담당 | 의존 | 작업·산출물 | 완료 조건 |
|---|---|---|---|---|
| F00 | W1 A/B | 없음 | Python/Node/Docker/FFmpeg 버전·장비·계정 확인 | 환경 기록; 미지원 항목 명시 |
| F01 | W1 A | F00 | 실제 provider 5개 한국어 샘플 및 렌더 1개, model manifest | ID·비용·권리·fallback 증거; G0 |
| F02 | W1 B | F00 | 5 SKU·전사·컷 정답 fixture와 UI 흐름 | 자료 권리와 정답 기준 기록 |
| F03 | W2 A/B | F00 | monorepo manifests, lockfiles, formatter/linter, 계약 생성·CI | clean install/build/검사 재현 |
| F04 | W2 A | F03 | Compose CPU 기본, Postgres/Redis/볼륨, non-root, healthcheck | 빈 환경 시작·재시작·migration 성공 |
| F05 | W2 A | F04 | DB entities·constraints·Alembic, 인증·프로젝트 소유권 | 다른 프로젝트 접근 차단; T10 |
| F06 | W2 A | F05 | 파일 격리·magic MIME·hash·ffprobe·권리 원장 | 경로 탈출/위조 MIME 거절; T09/T10 |
| F07 | W2~3 A | F05 | Job/outbox/lease/heartbeat/mock provider | 중복 전달·worker 종료 복구; T07 |
| F08 | W3 A | F07 | 예산 예약·확정·취소·unknown 조정 | 동시 예약 상한 및 불확실 과금 보존; T08 |
| F09 | W3 A/B | F05,F06 | 상품/claim 입력·승인·철회 및 화면 | 미승인 claim의 생성/내보내기 제약; T02/T09 |
| F10 | W3 A/B | F01,F07,F09 | 구조화 storyboard, 3템플릿, 수정·승인 | 거절/불완전 JSON 처리; T02 |
| F11 | W4 A | F06 | STT timestamps, 프록시·썸네일·무음/컷 후보 | CER·싱크·컷 정답 비교; T04/T05 |
| F12 | W4~5 A/B | F11,F09 | EDL·caption 매핑, 편집 UI, undo/redo/snapshot | 재열기 동일 EDL; 원본 hash 불변; T03 |
| F13 | W6 A | F08,F10,F12 | TTS/업로드 fallback, 음악 ducking, FFmpeg render plan | 출력 규격·길이·음량 실측; T06 |
| F14 | W6 A/B | F13 | 5 SKU 원고→수정→렌더→재열기 | 원본 손실 없음; G1 |
| F15 | W7 A/B | F08,F13 | QA report·단계 승인·revision 무효화·내보내기 | 미승인/철회/과거 revision 차단; T02/T09/T13 |
| F16 | W7 A | F04,F15 | 로그/metric, 삭제·정리, DB+파일 백업·복원 | 복원 프로젝트 재렌더; T12 |
| F17 | W7~8 B | F12,F15 | 360/768/1440px, 키보드·스크린리더 검증 | T11 증거·결함 수정 |
| F18 | W8 A/B | F14~F17 | 20편 수락 시험·실패 주입·운영 문서 | T01~T13 증거; G2 필수 항목 통과 |
| F19 | W9~10 A/B | F18 | 결함·회귀·설치/복원 재검증 | 잔여 결함과 출시 판단 기록 |

## 구현 상태 상세

| 작업 | 현재 상태 | 남은 범위 |
|---|---|---|
| F00 | CPU/RAM/GPU 탐지·CPU 도구 실행 확인 | 실제 계정·모델·품질 benchmark |
| F03 | Python/Node lock·계약·웹 build·검사 구성 | 원격 CI 실제 실행 |
| F04 | API/DB/Redis/worker/web CPU 기동 확인 | GPU/S3 선택 구성 |
| F05 | 인증·프로젝트 및 현재 엔터티 migration | 실제 공급자/운영에 필요한 후속 엔터티 |
| F06 | 4개 형식 실제 probe·권리·hash·상한 검증 | 삭제/보존·고아 파일 조정은 F16 |
| F07/F08 | 공통 mock probe·lease/outbox·비용 검증 | 각 실제 provider adapter 및 과금 검증 |
| F09 | 상품/주장 등록·사람 검토·화면 검증 | 실제 5 SKU 검수 |
| F10/F12 | 3종 수동 씬·EDL·자막·전사·snapshot·undo/redo | 자동 생성·STT·고급 프록시 편집 |
| F13/F15 | 로컬 CPU 렌더·업로드 음성/음악·기술 QA·사람 승인·export | 실제 TTS·5 SKU/20편·운영 품질 수락 |
| F17 일부 | 전체 수동 흐름 360/768/1440px·자동 a11y·키보드 | 실제 screen reader |
| F16 | 백업·격리 복원·EDL 재렌더·삭제 원장·정리·상한·경보 | 별도 매체 복제·운영 전환 및 실자료 검증 |
| F01/F02/F11/F14/F18/F19 | 전체 완료 아님 | 아래 작업표와 다음 구현 순서 적용 |

## 첫 구현 단위

F00 → F03/F04 → F05의 순서로 실제 기반 코드를 작성하되 F01을 함께 검증한다. 첫 수직 기능은 인증된 프로젝트 생성·조회·다른 소유자 차단·PostgreSQL migration까지로 한정한다. 미통과 공급자의 실제 제출 기능은 연결하지 않는다.

## 기능 완료 정의

코드 + 계약 + migration + 오류/권한/비용 처리 + 재현 가능한 검사 + 문서 + 알려진 제한을 함께 제공한다. 상태는 미착수/진행/차단/mock 검증/실연결 검증/완료로 구분한다. 요구사항·작업 ID·테스트·증거를 PR에 연결한다.

## P1/P2 대기 목록

P1: URL/PDF, 장시간 방송 자동 재편집, QR 녹화, 성과 CSV, 추가 포맷/NLE 왕복 검증. P2: 아바타·음성 복제·정교한 편집·실시간 공동편집. 기본 feature flag는 꺼짐이며 숨겨진 UI 외에도 서버가 차단한다.

## 착수 시 확정할 설계

인증 방식, 큐 라이브러리, 공유 Python 패키지, 공급자·모델, 저장소 크기·업로드 상한, 백업 보존·삭제 정책, 장비 성능 목표를 ADR로 정한다. 임시 결정을 구현 완료로 간주하지 않는다.
