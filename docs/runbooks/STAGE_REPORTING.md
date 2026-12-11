# 단계별 완료 보고서 생성

각 단계가 완료되면 `docs/stages/records/sNN-name.json`을 추가하고 생성기를 실행한다. 단계 데이터에는 버전·날짜·범위·처리 결과·실제 검사·근거·다음 단계가 필요하다. 실제 자료로 진행하지 못한 단계는 blocked로 기록하고 이유를 명시한다. 이전 검증 결과는 historical로 표시하여 이번 재시험과 구분한다.

```powershell
.\.venv\Scripts\python.exe scripts/build_stage_reports.py
.\.venv\Scripts\python.exe scripts/build_stage_reports.py --check
```

생성 위치: 전체 목록 `docs/stages/index.html`, 단계별 `docs/stages/reports/sNN-name.md` 및 동일 이름 `.html`. HTML은 브라우저에서 직접 열 수 있고 외부 CDN·폰트·데이터 요청이 없다. 상태 필터와 키보드 탐색, 인쇄를 지원한다.

공개 근거 경로만 기록하고 키·원문 전사·비공개 .local 자료를 넣지 않는다. 근거 문서가 없거나 경로가 저장소 밖으로 벗어나면 생성을 차단한다. 생성 결과를 직접 수정하지 않고 JSON과 report-template.html을 고친 뒤 재생성한다. --check는 변경된 문서를 자동 덮어쓰지 않고 불일치를 알린다. 기존 기록은 같은 파일을 새 단계로 재사용하지 않고 새 ID로 추가한다.

단계 완료와 출시 게이트를 각각 기록한다. 실제 G0/G1/G2 수락은 해당 증거가 준비된 뒤 판정한다.
