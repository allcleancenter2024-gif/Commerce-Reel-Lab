# 개발 문서 안내

| 문서 | 읽는 목적 |
|---|---|
| architecture/IMPLEMENTATION_BLUEPRINT.md | 전체 흐름·모듈·상태·미디어·보안 |
| specs/DATA_API_CONTRACT.md | 데이터 필드·관계·API·오류·동시성 |
| specs/SCREEN_FLOW.md | 화면 책임·사용자 흐름·편집 원칙 |
| planning/IMPLEMENTATION_BACKLOG.md | 의존성·순서·산출물·완료 정의 |
| qa/ACCEPTANCE_MATRIX.md | T01~T13·G0/G1/G2·보고서 양식 |
| runbooks/LOCAL_DEVELOPMENT.md | 설치·비밀·장애·백업/복원 준비 |
| model-manifest/README.md | 실제 공급자 검증 기록 |
| adr/0001-document-authority.md | 문서 권한 및 변경 절차 |

원문 계획서와 지시서를 우선 읽는다. 전체 설계와 실제 구현 증거를 구분한다. 첫 API 기반 검증은 [검증 보고서](qa/reports/API_FOUNDATION_2026-12-11.md), 상세 구현 결정은 [ADR 0002](adr/0002-api-foundation.md)에 기록했다. 제품 전체 기능은 미완료다.

## 현재 구현과 다음 작업

- [작업실 기반 검증 보고서](qa/reports/WORKSPACE_FOUNDATION_2026-12-11.md)
- [공통 core·원본·worker 결정](adr/0003-shared-core-and-probe-worker.md)
- [작업실 UI 설계](specs/WORKSPACE_UI_DESIGN.md)
- [다음 구현 순서](planning/NEXT_IMPLEMENTATION.md)

- [수동 편집·렌더 검증](qa/reports/MANUAL_RENDER_2026-12-11.md)
- [편집·로컬 렌더 결정](adr/0004-versioned-manual-editing-and-local-render.md)

- [v0.2.0 운영 검증](qa/reports/OPERATIONS_2026-12-12.md)
- [운영·백업·복원 명령](runbooks/OPERATIONS.md)
- [운영 보호·릴리스 결정](adr/0005-operations-and-release-version.md)

- [v0.2.1 분석 보조 검증](qa/reports/MEDIA_ANALYSIS_2026-12-12.md)
- [로컬 분석 보조 사용법](runbooks/MEDIA_ANALYSIS.md)

- [G0 준비·품질 측정 절차](runbooks/PROVIDER_QUALITY_VALIDATION.md)
- [품질 증거와 분석 계층 결정](adr/0006-quality-evidence-and-analysis-boundaries.md)

- [v0.2.2 G0 준비·품질·구조 검증](qa/reports/G0_QUALITY_VALIDATION_2026-12-12.md)

- [단계별 완료 보고서 전체 대시보드](stages/index.html)
- [단계별 보고서 생성 절차](runbooks/STAGE_REPORTING.md)
- [v0.2.3 보고 체계 검증](qa/reports/STAGE_REPORTING_2026-12-12.md)
