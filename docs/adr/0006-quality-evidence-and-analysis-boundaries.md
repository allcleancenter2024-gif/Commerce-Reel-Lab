# ADR 0006 — 품질 증거와 분석 계층 분리

2026-12-12, v0.2.2.

## 결정

분석 HTTP 모듈은 인증·DTO·응답만 처리한다. 업무 로직은 commerce_core/media_analysis.py, 요청 계약은 commerce_api/analysis_schemas.py에 둔다. core는 FastAPI·HTTP 응답 형식에 의존하지 않는다.

품질 측정은 commerce_core/quality.py의 순수 계산과 별도 CLI로 수행한다. 정답·관측 누락, 불일치 경계, 중복 데이터가 수락 통과로 보이지 않도록 표본 수와 미측정을 명시한다. 합성/실자료·소음 조건을 분리하며 계산기만으로 G0/G1/G2를 승인하지 않는다.

G0 시험 준비는 commerce_core/provider_validation.py에서 증거 계약·해시·길이·예산을 확인한다. 모델 목록 접근은 scripts/provider_preflight.py에서만 수행하고 앱 worker에는 live 경로를 연결하지 않는다. 프로젝트 자격증명은 실행 환경의 범용 키와 분리한다. 시험 자료의 사람 검토·권리 표시는 운영자 기록이며 프로그램이 실제 사실·권리를 인증하지 않는다.

## 종속성과 한계

사용 중인 dotenv를 직접 Python 종속성으로 선언했다. OpenAI SDK·STT 모델의 신규 런타임 종속성은 도입하지 않았다. 새 검증 계약은 JSON Schema/TypeScript로 생성한다. DB schema·실제 공급자 활성화는 변경하지 않는다.

캐시 없는 웹 이미지 빌드에서 npm lock의 tinyglobby 미배포 버전이 드러났다. 같은 프로젝트 manifest로 별도 디렉터리에서 공식 메타데이터를 재해석하여 lock을 교정하고 원본 lock은 비공개 로컬에 보존했다. 깨끗한 설치·계약·빌드·브라우저 검증으로 재현성을 판단한다.
