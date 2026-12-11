# 요구사항 추적 및 수락 시험

현재 T02/T03/T06~T11의 수동·로컬 구현을 합성 자료로 부분 검증했다. v0.2.2 백엔드 122개, 360/768/1440px 전체 수동 제작 흐름이 통과했다. T12의 합성 자료 DB/파일 격리 복원·동일 EDL 재렌더와 삭제 기록 적용도 검증했다. 증거는 [운영 검증 보고서](reports/OPERATIONS_2026-12-12.md)에 있다. 실제 공급자·STT/컷 품질 수락·5 SKU/20편·별도 매체 복구·화면 낭독기와 전체 G0/G1/G2는 미완료다. 아래 표의 수치는 수락 목표이며 모두 달성한 결과가 아니다.

| 시험 | 명세 연결 | 구현 위치/작업 | 검증 및 합격 증거 |
|---|---|---|---|
| T01 공급자 | §5, §8 | worker/providers, F01 | G0 한국어 5개, 실제 ID/비용/권리/확인일; 미승인 disabled |
| T02 JSON/근거 | §3~5 | contracts/API/review, F09/F10/F15 | 오류 JSON·거절·불완전 응답 및 미승인 주장 내보내기 0건 |
| T03 EDL | §3, §6 | domain/editor, F12 | 삭제/undo/redo/재열기 시간 일치; 원본 hash 전후 동일 |
| T04 자막 | §6, §8 | worker/STT/captions, F11 | 깨끗한 음성 CER≤10%, p95 싱크≤250ms; 소음 별도 |
| T05 컷 | §6, §8 | worker/scene detection, F11 | 정답 컷 ±0.5초 매칭 F1≥0.85 |
| T06 렌더 | §6, §8 | worker/render, F13/F18 | 20편 중 ≥19 성공; 성공 파일 규격·길이 ±1프레임 |
| T07 실패 | §4 | jobs/outbox/recovery, F07 | 429/5xx/timeout/worker 종료/응답 유실; 중복 제출 안전성 |
| T08 예산 | §3~4 | costs/jobs, F08 | 초과·동시 예약 거절; unknown 자동 재제출 없음 |
| T09 권리 | §3, §9 | assets/claims/exports, F06/F15 | 미승인·철회 차단; 원본/파생본 삭제·보존 처리 |
| T10 보안 | §9 | auth/uploads, F05/F06 | 타 프로젝트 403/404; 경로 탈출/SSRF/위조 MIME 차단 |
| T11 UI | §7 | web, F17 | 360/768/1440px, 키보드·스크린리더 검사 증거 |
| T12 복원 | §9 | infra/runbooks, F16 | DB+assets 백업 복원 후 열기 및 동일 EDL 재렌더 |
| T13 상품 | §7~8 | evidence/review, F14/F15 | 5 SKU 외형·주장 사람 승인; 가짜 후기 없음 |

T10의 URL/PDF SSRF는 P0 경로 미제공·차단을 검증하며, 도입 시 네트워크 방어 시험을 추가한다.

v0.2.2는 `scripts/evaluate_quality.py`로 정규화 규칙·가중 CER·nearest-rank p95·±500ms 일대일 컷 F1을 재현한다. 결과는 합성/실자료 및 깨끗한/소음 표본을 분리한다. 실제 입력을 준비하기 전 T04/T05는 미측정이며 지표 통과만으로 전체 게이트를 통과시키지 않는다.

최신 증거는 [v0.2.2 검증 보고서](reports/G0_QUALITY_VALIDATION_2026-12-12.md)를 따른다.

## 시험 계층

- unit: 상태 전이, EDL 매핑, revision 무효화, 비용 계산. 제안 도구: pytest.
- integration: 실제 PostgreSQL·Redis·로컬 저장소에서 트랜잭션/outbox/lease/권한 검증. SQLite로 대체하지 않는다.
- e2e: 브라우저에서 상품 입력→편집→mock 렌더 결과→승인·다운로드. 제안 도구: Playwright. mock 결과는 실제 미디어 품질 수락 증거에서 제외한다. v0.2.1의 FFmpeg 후보·프록시 검증도 합성 자료이며 T04/T05 실자료 품질 통과를 뜻하지 않는다.
- media/live: 실제 fixture와 공급자 검증, ffprobe 및 수동 검수. 명시적 별도 실행으로 유료 호출을 분리한다.

pytest·Playwright가 설치되어 있으며 정확한 실행 명령은 루트 README를 따른다. Python test_<behavior>.py, 브라우저 <flow>.spec.ts 이름을 시작 규칙으로 사용한다. 커버리지 백분율 목표는 미정이며 핵심 위험 시나리오의 통과가 우선이다.

## 표본·측정

5 SKU×4변형=20편, 15/30초·세로/가로 원본·깨끗한/소음 음성을 포함한다. 전사 정규화의 공백·문장부호 규칙을 고정한다. CER=(삽입+삭제+치환)/정답 문자수. 싱크 p95는 수동 기준 경계 절대 오차로 계산하고 표본 수·산식과 원자료를 보존한다. 컷은 일대일 매칭으로 precision/recall/F1을 기록한다.

성공 파일은 코덱·픽셀 형식·SAR·해상도·fps·duration과 hash를 저장한다. −14~−16 LUFS 및 −1dBTP 이하는 내부 목표로 실측·조정한다. 렌더 벽시계, p50/p95, RAM, 디스크, API 비용을 장비별 기록한다.

## 게이트

G0: 공급자·권리·비용·한국어 샘플·렌더 1개·fallback. 미통과 공급자 제외.
G1: 5 SKU에서 원고→수정→렌더→재열기, 원본 불변.
G2: T01~T13 필수 항목, 20편 수락, 백업·복원, 예산·권리·승인 차단. 필수 실패 시 출시 보류.

## 보고서 양식

- 실행일 / 실행자 / 환경 / source snapshot:
- 시험 ID / 실제 명령 / fixture 및 hash:
- 예상 / 실제 / 원자료·로그·화면·ffprobe 경로:
- mock 또는 live / 실제 비용 / 비밀 제거 확인:
- 통과·실패·미실행 / 관련 결함 / 재검증 결과:
