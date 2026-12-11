# v0.2.1 로컬 미디어 분석 보조 검증

실행일: 2026-12-12. 중단 지점: v0.2.0 F16 운영 보호 이후. 작업: F11 중 실제 공급자 없이 진행 가능한 로컬 분석·편집 보조. 제품 버전은 0.2.1, DB schema는 0004_operations이며 migration은 없다.

## 결과

- 승인된 WAV/MP4에서 FFmpeg 무음(-35dB·500ms), 장면 전환(score 0.3)을 원본 기준 정수 ms 후보로 저장한다.
- 저해상도 영상/음성 프록시, 영상 썸네일을 만들고 소유권·현재 revision·권리·원본/파생본 hash를 확인한 뒤 제공한다.
- 작업실에서 후보를 검토하고 선택한 무음만 기존 EDL·snapshot 경로로 삭제한다. 분석 자체는 승인·revision을 바꾸지 않는다.
- 선택 삭제는 기존 revision 증가·승인 무효화·undo/redo를 사용한다. 자동 삭제·자동 승인은 없다.
- 기존 outbox·lease/heartbeat/fencing·취소·재시도·CPU 직렬화·저장 예약·시간/공간 제한을 재사용한다.
- 파생본은 renders/job/lease 아래 보관하여 저장량·백업·프로젝트 삭제 범위에 들어간다. 완료 분석 파일은 고아 정리에서 보호한다.

## 검증

| 명령/범위 | 관측 결과 |
|---|---|
| `docker compose --profile test run --build --rm test-runner` | 103 passed; PostgreSQL 실제 통합, FFmpeg 실제 실행 |
| `python -m pytest tests/unit -q --tb=short --basetemp .local/test-runs/analysis-20261212-a71c` | Windows 52 passed; 위 103개에 포함된 단위검사의 호스트 재검증 |
| `python scripts/run_e2e.py` | 360/768/1440px 3 passed; 기존 제작/렌더/내보내기와 신규 후보·프록시, 자동 접근성 |
| `ruff check services packages/core tests scripts` | 통과 |
| `ruff format --check services packages/core tests scripts` | 81개 파일 통과 |
| `python scripts/check_versions.py` | 0.2.1 일치 |
| `python scripts/export_contracts.py --check`, `npm run contracts:check` | 계약 일치 |
| `npm run web:build`, `npm run web:utils` | 빌드 및 유틸리티 6개 통과 |
| `python -m pip check`, `npm ls --depth=0` | 설치 의존성 충돌 없음; workspace 0.2.1 동기화 |
| `npm ci --ignore-scripts` | lock 기준 재설치; 실행 당시 npm audit 취약점 0건 |
| `uv sync --locked` | lock 기준 Python 설치·제품 metadata 0.2.1 동기화 |
| `docker compose config --quiet`, `docker compose up -d --build --wait api redis worker web` | 설정 유효, API/web/worker/PostgreSQL/Redis health 통과 |

합성 WAV의 0~1000ms 무음, 검은색→흰색 합성 영상의 1000ms 컷, audio 없는 영상, 프록시/썸네일 응답을 확인했다. 다른 소유자·미승인 권리·과거 분석 차단, 예산 0 로컬 작업, 저장 예약 해제, 원본 시간→EDL 삭제·undo/redo를 검사했다. Windows 단위검사의 최초 임시 폴더 권한 오류는 프로젝트 전용 임시 경로로 해결했다. 시험 모듈 이름 충돌 및 이전 버전 고정 assertion도 수정했다.

스크린샷: `.local/analysis-360.png`, `.local/analysis-768.png`, `.local/analysis-1440.png`. 소스 증거는 `MEDIA_ANALYSIS_SOURCE_SHA256.json`이다. 원문 AGENTS.md는 보존하며 초기 미구현 상태 설명은 README에서 구분했다.

## 잔여 작업과 한계

F11 전체 완료가 아니다. 실제 STT와 한국어 CER·p95 싱크, 실자료 컷 F1은 미측정이다. 합성 자료의 정확한 컷 탐지는 T05의 실제 품질 통과가 아니다. 장면 후보는 검토용 시간이며 자동 컷 적용은 하지 않는다. 후보 목록은 각 1000개 상한이며 한 번에 선택 무음 최대 100개를 적용한다.

F01/F13의 실제 공급자 계정·모델 ID·권리·과금·한국어 5개 샘플 확인과 F02/F14/F18의 권리 확보 5 SKU·20편, 정답 전사·컷, 상품 사람 검수가 남아 있다. 실제 화면 낭독기·별도 매체 복원·장비 성능도 후속이다. 실제 공급자는 disabled, G0/G1/G2는 미통과이며 공개 출시 완료로 표시하지 않는다. 신규 분석 파생본을 포함한 별도 매체 복원 리허설은 이번에 수행하지 않았다.

다음 작업 순서는 `docs/planning/NEXT_IMPLEMENTATION.md`와 모델 manifest에 따른다. 실제 키는 서버 측 설정에서만 관리하고 보고서·대화에 기록하지 않는다.
