# 수동 편집·로컬 렌더 검증

실행일: 2026-12-11, Windows 로컬 Docker CPU. 기준: 개발 계획서/지시서 v2. 원문 및 AGENTS.md는 변경하지 않았다. 소스 식별은 MANUAL_RENDER_SOURCE_SHA256.json을 사용한다.

## 구현 결과

- 3개 빈 씬 템플릿, 대본·claim/asset 연결, 수동 자막과 원본 시간 전사.
- 정수 ms의 EDL, 트랙 겹침/범위 검사, 원본↔출력 매핑, 모든 트랙 구간 삭제, 자막 재검토 표시.
- 불변 내용 snapshot·hash, 단조 증가 revision, undo/redo·재열기. 삭제 후 재사용한 원본 단어 ID의 시간도 변경 거절.
- 승인 무효화, 현재 버전 근거/대본 승인, local 작업 outbox·lease·heartbeat·취소·복구.
- 실제 CPU FFmpeg 렌더, 허가 음성/음악 업로드·ducking, ASS/SRT/TXT, 기술 검사·음량 측정.
- 검수용 저해상도 프록시와 최종 출력 분리. 현재 렌더를 사람이 검수·최종 승인한 뒤 파일 내려받기.
- 수정·권리 철회·파일 변조·다른 소유자 접근 시 export 차단. mock 점검 성공은 rendered로 바꾸지 않는다.

## 실행과 결과

| 검사 | 결과·범위 |
|---|---|
| Ruff check/format | Python 코드·마이그레이션 검사 통과 |
| Python 계약 및 TS 계약 drift | 생성 OpenAPI/JSON Schema와 타입 일치 |
| npm web build/typecheck | 통과 |
| npm web:utils | 6개 통과 |
| PostgreSQL + 실제 FFmpeg | 73개 통과: unit 33, integration 40 |
| Playwright | 360/768/1440px 전체 흐름 3개 통과 |
| axe 및 키보드 | 테스트 화면의 지정 WCAG 태그 검사·모달 Escape/포커스 복귀 통과 |
| npm ls --all / npm audit | 의존성 트리 정상, 실행 당시 보고된 취약점 0 |
| Compose | migration 0003_editing, API/worker/web/DB/Redis 정상 기동 |

명령은 README와 LOCAL_DEVELOPMENT.md에 있다. 브라우저 검증은 합성 계정을 만들고 종료 시 접근을 철회한다. 키·Authorization header는 보고서에 넣지 않는다. 원격 GitHub CI는 실행하지 않았다.

## 미디어 증거

PostgreSQL 통합 시험에서 합성 녹색 PNG로 실제 15초(450프레임)·30초(900프레임) Full HD 영상을 인코딩했다. 30초 시험에는 440Hz 음성과 220Hz 음악의 합성 tone을 사용하여 믹싱·ducking·실제 음량 측정 경로를 검사했다. 측정값이 −16.5~−13.5 LUFS, true peak ≤−0.9dBTP 범위인지 검증했다. 이는 음성 자연스러움이나 상품 품질 평가가 아니다.

ffprobe로 1080×1920/30fps/H.264/yuv420p/SAR 1:1/AAC stereo 48kHz/길이 ±1프레임/프레임 수를 확인했다. 15초 무음은 LUFS·피크를 null로 기록하며 명시적 경고 및 사람 오디오 검토를 요구한다. 기술 검사는 실제 외형·주장·자막 가독성의 승인과 별개다.

브라우저 시험은 합성 자료로 씬 편집→자막 검토→타임라인→undo/redo→단계 승인→로컬 렌더→검수→최종 승인→MP4/SRT/TXT 다운로드를 수행한다. 한국어 ASS 자막이 실제 출력에 포함된 프레임은 [합성 렌더 프레임](screenshots/SYNTHETIC_RENDER_FRAME.png)에서 확인했다. 이는 원본 출력에서 540×960으로 축소한 검증 이미지다. screenshots/EDITOR-{360,768,1440}.png 및 REVIEW-{360,768,1440}.png가 화면 증거다.

## 발견 및 수정

동일 테스트 파일명 수집 충돌, 드롭다운 선택자 오류, 짧은 음원/씬의 내부 검증 오류 가능성, 탭 전환 시 미저장 초안 소실, 프로젝트와 작업 잠금 순서, 로컬 작업 임대 만료를 외부 제출 불확실로 취급하는 문제를 수정했다. 성공한 중간 인코딩 파일은 정리한다. 읽기 전용 컨테이너의 글꼴 캐시는 /tmp로 분리하여 쓰기 경고를 수정했다.

## 남은 범위

전체 제품·G0/G1/G2 완료가 아니다. 실제 공급자 자격/모델/권리/과금, STT/TTS·분석 후보, 한국어 CER/싱크/컷 F1, 실제 5 SKU·20편 수락, 화면 낭독기, 백업·복원·삭제/보존·고아 정리·저장량 상한·운영 경보가 남아 있다. 합성 계정의 검증 자료와 렌더 파일은 로컬 볼륨에 남는다. 다음 작업은 F16 운영 보호와 복원이다.

화면 이미지의 공통 경로는 최신 회귀 결과로 갱신될 수 있다. 해당 단계의 소스는 위의 별도 해시 원장을 따른다.
