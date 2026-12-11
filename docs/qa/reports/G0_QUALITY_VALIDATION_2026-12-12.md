# v0.2.2 — G0 준비·품질 측정·구조 및 종속성 검증

실행일: 2026-12-12. 시작 버전 0.2.1, 결과 버전 0.2.2. DB schema는 0004_operations 그대로이며 migration은 없다.

## 구현 결과

- 오프라인 CER·싱크 p95·컷 F1 계산과 JSON Schema/TypeScript 계약을 추가했다. 합성/실자료·깨끗한/소음 조건을 분리하고 미측정을 통과로 바꾸지 않는다.
- G0 사전검사는 실제 시험 계획의 모델·지역·조건·단가/예산, 녹음·정답 해시·WAV 길이·원본 중복·사람 검토 기록·타임스탬프 확인 상태를 검사한다.
- 프로젝트 자격증명과 실행 환경의 범용 키를 분리했다. 실제 프로젝트 .env에는 공급자 키가 없다. 상속된 범용 키는 사용하지 않았다.
- 선택적인 모델 목록 접근 검사는 고정된 공식 HTTPS endpoint만 사용하고 redirect·환경 proxy·자동 재시도·응답 본문 기록을 차단한다. 이번 실행은 프로젝트 키 부재로 네트워크 요청 전에 차단되었다.
- 분석의 업무 로직을 공통 core로, DTO를 독립 schema로 분리했다. HTTP 모듈은 인증·입출력을 담당한다.
- 직접 사용하는 python-dotenv를 명시적 Python 종속성으로 선언했다. STT/OpenAI SDK 신규 런타임 종속성은 없다.
- 백업 시 오래된 QA 소스 해시를 복사하는 문제를 고쳐 현재 소스 해시를 매번 계산한다.

## 발견 오류와 자동 수정

캐시 없는 Docker 웹 빌드에서 tinyglobby 0.2.27 tarball이 404로 실패했다. 공식 npm 메타데이터상 같은 Vite 8.4.2의 요구는 ^0.2.17인데 잠금 파일에는 ^0.2.27이 들어 있었다. 별도 디렉터리에서 동일한 root/workspace manifest로 lock을 재생성·비교하고 적용했다. 변경은 tinyglobby 0.2.17, PostCSS 8.5.35 및 Vite/plugin-react 배포 메타데이터 네 항목이다. 제품의 직접 의존 범위는 바꾸지 않았다. 이전 lock은 비공개 .local/g0에 보존했다.

모델 목록을 받았다는 이유만으로 지정 모델도 있다고 판단하는 검사를 보강했다. 누락된 시간 경계가 모두 빠진 경우도 실패로 처리한다. WAV는 해시를 검증한 동일 바이트에서 읽고 frame 수·길이·표본 형식을 확인하여 파일 재읽기와 잘린 녹음 문제를 줄였다.

## 관측된 검증 결과

| 검사 | 결과 |
|---|---|
| `docker compose --profile test run --build --rm test-runner` | 122 passed; 실제 PostgreSQL 및 FFmpeg 포함 |
| Windows `pytest tests/unit ... --basetemp .local/test-runs/quality-20261212-e42f` | 71 passed; 위 시험의 단위 부분을 호스트에서 재확인 |
| `python scripts/run_e2e.py` | 360/768/1440px 전체 제작·분석·프록시·렌더·내보내기 및 자동 접근성 3 passed |
| Ruff lint / format | 통과, Python 90개 파일 형식 일치 |
| Prettier check | 통과 |
| 버전 / API·JSON·TS 계약 검사 | 0.2.2 일치·계약 일치 |
| `npm ci --ignore-scripts --prefer-online` | 교정된 lock에서 설치 성공, 실행 당시 audit 취약점 0건 |
| `uv sync --locked`, `pip check`, `npm ls --depth=0` | 설치 및 직접/전이 종속성 일치·충돌 없음 |
| 웹 production build / 웹 유틸리티 | 성공 / 6개 통과 |
| Compose config / API·web·worker·PostgreSQL·Redis | 설정 유효 / healthy |
| 합성 계산기 교정 | CER 0.1, p95 250ms, 컷 F1 1.0; 실자료 품질 증거 아님 |
| G0 실제 준비 | PROJECT_KEY_MISSING 및 시험 계획/실자료 미준비로 blocked |
| DB+파일 백업·격리 복원·동일 EDL 재렌더 | 성공; 파일 322개 무결성 확인, 분석 프록시/썸네일 9개 포함 |
| 백업 소스 증거 | 백업 내부 scripts/operate.py 해시가 수정된 현재 코드와 일치 |

복원은 격리 내부 네트워크에서 호스트 포트 없이 수행했고, 복원 계정은 비활성화했다. 운영 DB에 덮어쓰지 않았으며 원래 서비스는 자동 재개되었다. 재렌더 파일은 기술 QA를 통과했으나 합성 무음 자료라 음량은 미측정·사람 검토 경고가 유지되었다. 이 복원은 별도 물리 매체의 재해 복구를 증명하지 않는다.

소스 증거: `G0_QUALITY_SOURCE_SHA256.json`. 비밀 제거 복원 증거: `G0_QUALITY_RESTORE_PROOF_2026-12-12.json`. 계산기·준비 검사 원자료는 비공개 `.local/g0`에 있다. 원격 GitHub CI는 미실행이며 오프라인 교정 단계만 구성에 추가했다.

## 실제 G0와 후속 단계

현재 프로젝트 전용 공급자 키, 실제 model ID·지역·조건·단가, 권리와 정답이 확인된 한국어 음성 5개가 없다. 실제 녹음·STT 호출·과금·단어 시간 품질은 검증하지 않았다. 실제 5 SKU·20편 및 상품 외형·주장 사람 검토, 실제 화면 낭독기·장비 benchmark·별도 매체 복구도 남아 있다. G0/G1/G2는 미통과다.

[실행 절차](../../runbooks/PROVIDER_QUALITY_VALIDATION.md)와 [빈 시험 양식](../../model-manifest/stt-trial.example.json)에 자료를 준비한 후 실제 공급자 adapter·호출 결과·비용/실패 처리를 검증한다. 타임스탬프 지원은 모델별로 별도 확인하며, 전사 텍스트에서 시간을 추정하여 사실처럼 저장하지 않는다.

2026-12-12 [OpenAI 공식 파일 전사 문서](https://developers.openai.com/api/docs/guides/speech-to-text)와 [구조화 출력 문서](https://developers.openai.com/api/docs/guides/structured-outputs)를 확인했다. 단어 타임스탬프 옵션의 모델별 제약과 거절·불완전 응답의 별도 처리가 필요하므로 모델 이름·스키마 적합성만으로 실행/품질/사실성을 인정하지 않는다.
