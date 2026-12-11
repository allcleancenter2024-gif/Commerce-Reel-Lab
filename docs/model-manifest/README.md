# 공급자 검증 원장

원문 모델명·가격·종료일은 구현 시 공식 출처와 실제 계정으로 재확인한다. 이 원장은 아직 검증 결과가 없으며, 모든 live adapter는 disabled에서 시작한다. mock은 공급자 실연결 또는 품질 수락을 증명하지 않는다.

## 공급자별 상태

| 역할 | 후보 | 초기 상태 | fallback |
|---|---|---|---|
| 구조화 원고 | OpenAI | disabled / 미검증 | 수동 원고 |
| 상품 분석·번역 | Gemini | disabled / 미검증 | 수동 입력·검수 |
| 생성 클립 | Veo 또는 승인된 공식 API | disabled / 미검증 | 실사 영상 |
| 음악 | Lyria 또는 권리 확보 음원 | disabled / 미검증 | 사용자 허가 음원 |
| 로컬 LLM | LM Studio | disabled / 미검증 | 수동 원고 |
| STT | G0에서 선정 | disabled / 미검증 | 전사·자막 수동 입력 |
| TTS | G0에서 선정 | disabled / 미검증 | 음성 파일 업로드 |
| Flow | 수동 export import | API adapter 제외 | 권리 확인된 파일 import |

## 개별 검증 기록 양식

- provider / role / 실제 model ID / SDK 및 버전:
- endpoint / region / 계정 접근 가능 여부 / 확인일:
- 공식 문서 URL / 확인한 기능 및 제한 / 종료·변경 일정:
- input/output schema / 길이·비율·해상도 / 한국어 평가:
- capabilities / 취소·멱등성·operation 조회 / 실패 과금:
- 통화·단가·실측 비용 / 세금·저장·전송 포함 범위:
- 상업 이용·라이선스·데이터 보관 / 개인정보 조건:
- fixture hash / 5개 샘플 결과 / 실행 로그 경로:
- fallback / known limitations / 승인자 / approved 또는 disabled:

지원 여부를 모델명 추정으로 판단하지 않는다. 실제 거절·불완전 출력·timeout·rate limit을 공통 오류로 정규화한다. 정책 검증과 상품 사실의 사람 승인은 별도다.


## v0.2.2 준비 도구

`stt-trial.example.json`은 빈 시험 계획 양식이며 실제 검증 결과가 아니다. [실행 절차](../runbooks/PROVIDER_QUALITY_VALIDATION.md)에 따라 `.local/g0/trial.json`과 권리·정답 자료를 준비한다. 프로젝트 키는 서버 `.env` 또는 전용 `CRL_G0_OPENAI_API_KEY`에서만 읽는다. 실행 환경에서 상속된 범용 `OPENAI_API_KEY`는 사용하지 않는다.

2026-12-12 공식 [파일 전사 문서](https://developers.openai.com/api/docs/guides/speech-to-text)를 확인했다. 단어 타임스탬프 옵션의 모델별 제약을 별도 확인해야 하므로 모델명만으로 편집용 시간 정보를 제공한다고 가정하지 않는다. 현재 actual model ID·지역·단가·권리·접근·실자료 품질은 미확정이며 공급자는 계속 disabled다.
