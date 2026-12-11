# v0.2.3 단계별 완료 보고서·반응형 대시보드 검증

실행일 2026-12-12. 제품 버전 0.2.3, DB schema 0004_operations. 새 외부 종속성·DB migration은 없다.

## 완료한 범위

`docs/stages/records/`의 단일 단계 JSON에서 각 Markdown과 독립 HTML, 전체 HTML 목록을 함께 생성한다. 과거 0.2.0/0.2.1/0.2.2 완료 단계를 historical로 요약했고, 이번 보고 체계 구축은 current/completed, 실제 G0는 current/blocked로 기록했다. 현재 5개 단계의 보고서 쌍과 전체 목록이 있다. 완료 단계는 4개, 대기 단계는 1개다.

각 보고서는 상태·버전·기록일·범위·처리 결과·관측 검사·조건·다음 단계·근거 문서를 담는다. 과거 검사 수치를 이번 실행으로 표시하지 않는다. 필수 검사에 blocked가 있거나 통과 검사가 전혀 없으면 completed로 기록할 수 없다. 보고서의 단계 완료와 전체 G0/G1/G2 판정은 별도로 표시한다.

## 구조·오류 처리

생성기는 HTML/Markdown 이스케이프, 단일 패스 템플릿 치환, 공개 근거 경로·존재·저장소 경계·출력 경계·날짜·ID·순서·최신 제품 버전을 검사한다. --check는 생성물 불일치에 실패하며 수동 변경을 덮어쓰지 않는다. 공개 문서에는 키·원문 전사·비공개 .local 데이터를 넣지 않는다.

G0 준비 점검은 설정 파일 접근 오류 시 traceback 대신 PROJECT_CONFIGURATION_UNREADABLE을 반환하도록 수정했다. dotenv의 환경변수 확장을 끄고 ${...} 자격증명 참조를 차단하여 실행 환경의 범용 키가 프로젝트 설정으로 유입되지 않게 했다. 실제 재점검에서는 프로젝트 전용 키와 trial.json이 없어 ready_for_live_trial=false, G0=false였다. 외부 음성 업로드·과금 호출은 수행하지 않았다.

새 단계 완료 시 보고서 쌍 생성과 검사를 수행하도록 AGENTS.md에 지침을 추가하고 CI에 drift 검사를 연결했다. 기존 지침 본문은 보존했다. 소스 해시 수집에도 docs/stages의 HTML·JSON을 포함했다. 보고서 단위검사는 임시 fixture로 격리해 컨테이너가 전체 문서 디렉터리를 복사할 필요가 없도록 했다.

## 실제 검증

| 범위 | 결과 |
|---|---|
| Docker 전체 unit/integration | 133 passed; 실제 PostgreSQL·FFmpeg 포함 |
| Windows 단위검사 | 82 passed; 위 전체 검사의 단위 부분 재확인 |
| 전체 브라우저 | 6 passed: 기존 제작 흐름 3개 + 단계 대시보드 3개 |
| 대시보드 화면 크기 | 360/768/1440px, 화면 가로 넘침 없음 |
| 대시보드 기능·접근성 | 상태 필터·키보드 포커스·문서 이동·axe WCAG 자동 검사 통과 |
| 로컬 HTML | 외부 HTTP 요청·페이지 JavaScript 오류 0건 |
| 생성·일치·근거 검증 | 단계별 5쌍과 전체 HTML 생성, --check 통과 |
| Ruff / Prettier / 버전 / API·TS 계약 | 통과; 버전 0.2.3 일치 |
| uv sync / pip check / npm ci / 웹 build | 성공; 의존성 충돌 없음, 실행 시 npm audit 취약점 0건 |
| Docker API/web/worker/PostgreSQL/Redis | healthy |

주요 명령: `python scripts/build_stage_reports.py`, `python scripts/build_stage_reports.py --check`, `docker compose --profile test run --build --rm test-runner`, `python scripts/run_e2e.py`. 루트 README의 가상환경 경로·작업 디렉터리를 따른다. 원격 GitHub CI는 이번에 실행하지 않았다.

브라우저 증거는 비공개 `.local/stage-screenshots/index-{360,768,1440}.png` 및 `report-{360,768,1440}.png`다. 모바일 표를 세로 배치로 검토했다. 자동 axe 검사는 실제 화면 낭독기 시험을 대신하지 않는다. 이번 단계는 백업 코드를 변경하지 않았으며 0.2.3 별도 매체 복원 시험은 수행하지 않았다.

## 산출물과 후속

- [전체 반응형 대시보드](../../stages/index.html)
- [이번 단계 Markdown](../../stages/reports/s04-stage-reporting.md)와 [HTML](../../stages/reports/s04-stage-reporting.html)
- [실제 G0 대기 Markdown](../../stages/reports/s05-live-g0.md)와 [HTML](../../stages/reports/s05-live-g0.html)
- [생성·관리 절차](../../runbooks/STAGE_REPORTING.md)

다음 단계는 프로젝트 전용 공급자 설정·실제 모델/조건/예산·권리와 정답이 확인된 한국어 녹음 5개를 이용한 실제 G0다. 이 자료가 현재 준비되지 않아 대기 중이다. 실제 5 SKU·20편 수락, 실제 화면 낭독기·장비 성능·별도 매체 복원도 남아 있다. 전체 P0 및 G0/G1/G2 완료로 표시하지 않는다.

소스 증거는 `STAGE_REPORTING_SOURCE_SHA256.json`을 따른다.
