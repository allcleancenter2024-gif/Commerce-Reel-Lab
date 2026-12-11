# 공급자 G0 준비 및 오프라인 품질 측정 — v0.2.2

## 현재 상태

실제 STT/생성 공급자는 disabled다. 준비 점검은 자격증명·자료·조건을 확인하고 필요 시 공식 모델 목록을 GET으로 조회할 뿐 음성을 업로드하거나 과금 생성 요청을 제출하지 않는다. 작업실 접근 키는 공급자 키가 아니다.

## 프로젝트 자격증명과 시험 계획

프로젝트 `.env`의 빈 `CRL_G0_OPENAI_API_KEY`를 서버에서 설정한다. 전용 프로세스 환경변수 `CRL_G0_OPENAI_API_KEY`도 지원한다. 기존 프로젝트 `.env`의 `OPENAI_API_KEY`는 호환하지만, 실행 환경에서 상속된 범용 `OPENAI_API_KEY`는 사용하지 않는다. 키는 계획 JSON·보고서·명령 인수·대화에 넣지 않는다.

`docs/model-manifest/stt-trial.example.json`을 비공개 `.local/g0/trial.json`으로 복사하여 실제 model ID, 계정 지역, 조건 확인 근거, 확인 여부, 통화, 분당 최소 통화 단위의 단가 문자열, 예산을 채운다. 단가를 추정하여 자동 입력하지 않는다. 예산 추정은 파일당 최대 120초를 기준으로 올림한 보수적 값이며 실제 과금·반올림·고정 요금의 보장을 의미하지 않는다.

각 sample에는 고유 id, trial.json 기준 상대 audio_path/reference_path, 두 파일의 SHA256, origin(recorded/synthetic), audio_condition(clean/noisy), rights_ref, rights_confirmed, human_reference_reviewed를 기록한다. 두 경로는 시험 디렉터리 안에 있어야 한다. 중복 원본 해시는 여러 표본으로 인정하지 않는다. 실제 녹음 5개 이상과 이용 권리·사람 검토가 필요하다. 양식의 확인 값을 사실 확인 없이 true로 바꾸지 않는다.

시험 입력은 현재 PCM WAV, 25MiB 이하·120초 이하·1~2채널·8~192kHz다. reference_path의 JSON은 생성된 `packages/contracts/schemas/GroundTruth.json`을 따른다. `text`는 사람이 확인한 한국어 전사, `duration_ms`는 원본 정수 길이, `boundaries`는 고유 id/time_ms 목록이다. 단어 시간 검증을 요구하면 경계 정답이 필수다. 전사만 제공하는 모델의 응답으로 임의의 단어 시간을 만들지 않는다.

[공식 파일 전사 문서](https://developers.openai.com/api/docs/guides/speech-to-text)의 현재 모델·입출력·타임스탬프 제약을 확인하고, 실제 응답으로 지원을 검증한 뒤 word_timestamps_verified를 기록한다. 조건·접근·품질 확인은 각각 별도다.

루트 PowerShell에서 다음 명령을 사용한다. 새 output 파일명을 지정해야 하며 기존 증거를 덮어쓰지 않는다.

```powershell
.\.venv\Scripts\python.exe scripts/provider_preflight.py --trial-plan .local/g0/trial.json --output .local/g0/readiness.json
.\.venv\Scripts\python.exe scripts/provider_preflight.py --trial-plan .local/g0/trial.json --probe-openai --output .local/g0/model-access.json
```

첫 명령은 네트워크를 사용하지 않는다. 두 번째는 프로젝트 키가 있을 때 고정된 `https://api.openai.com/v1/models`만 조회한다. HTTP redirect·환경 proxy는 사용하지 않으며 키/응답 본문을 기록하지 않는다. 인증 실패나 일시 오류를 자동 재시도하지 않는다. 지정한 모델이 실제 목록에 없으면 차단한다. 모델 목록 접근은 해당 모델 실행·한국어 품질·권리·과금 확인을 대신하지 않는다.

## 품질 입력과 계산

`packages/contracts/schemas/QualityBatch.json`에 따라 실제 관측치와 정답을 모은다. `tests/fixtures/quality/synthetic_calibration.json`은 계산기 교정용이며 실제 오디오가 없는 합성 예시다.

```powershell
.\.venv\Scripts\python.exe scripts/evaluate_quality.py tests/fixtures/quality/synthetic_calibration.json --output .local/g0/calibration.json
```

실자료는 같은 계약의 별도 JSON 경로를 input으로 지정한다. source_hash는 평가 대상 원본의 해시다. 평가기는 제공된 관측치를 계산하며 음성을 인식하거나 source_hash의 원본 파일을 직접 검증하지 않는다. 원본·정답 파일의 검증은 준비 점검에서 수행한다.

- CER: NFC 정규화 후 Unicode 문장부호·공백을 제거한다. 대소문자·숫자·기호는 보존한다. Levenshtein 삽입+삭제+치환 수를 정답 문자 수로 나누며, 표본 전체 오류/문자 수를 합산한다. 빈 정답은 거절한다.
- 싱크: reference_boundaries/observed_boundaries의 동일한 고유 id를 매칭한다. 절대 시간 오차의 nearest-rank p95를 사용한다. 누락/추가 id가 있으면 p95가 작아도 통과하지 않는다. 목표는 250ms 이하이다.
- 컷: 정렬된 정답/예측에서 ±500ms 안의 일대일 최대 개수 매칭으로 TP/FP/FN과 F1을 계산한다. 목표는 0.85 이상이다. 양쪽 컷이 모두 없으면 지표는 미측정이다.
- origin(synthetic/recorded)과 clean/noisy/not_applicable를 분리한다. 관측치가 없으면 0점 또는 통과로 바꾸지 않고 미측정으로 남긴다.

보고서는 원문 전사·SKU·로컬 경로·경계 id를 출력하지 않는다. 입력 SHA256과 원본 해시·표본 수·지표만 보존한다. 실제 전사·개인정보가 있는 입력은 `.local`에 보관한다. G0/G1/G2는 이 계산기만으로 통과하지 않는다.

## 검증된 실행과 남은 작업

교정 입력에서는 CER 0.1, p95 250ms, 컷 F1 1.0이 나온다. 이는 공식 수락 품질 측정이 아니라 계산기 경계값 검증이다. 실제 한국어 표본·모델·공급자 호출 결과·5 SKU·20편은 아직 없다. 준비된 자료로 실제 호출/비용·권리·실패 처리를 검증한 뒤 별도 provider manifest에 증거를 기록한다.
