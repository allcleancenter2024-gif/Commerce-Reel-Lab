# 공통 계약

Pydantic DTO → JSON Schema/OpenAPI → TypeScript 타입으로 생성한다. 현재 프로젝트·원본·권리·상품/claim·작업/비용의 15개 schema를 제공한다.

원본은 services/api/commerce_api/{schemas,evidence_schemas,job_schemas}.py다. schemas/와 generated/, openapi.json은 직접 수정하지 않는다.

루트에서:

```powershell
.\.venv\Scripts\python.exe scripts/export_contracts.py
npm run contracts:generate
.\.venv\Scripts\python.exe scripts/export_contracts.py --check
npm run contracts:check
```

타입 생성기는 schemas 목록을 순회한다. API 실행 계약과 계획 계약을 구분하며 미구현 Scene/EDL/approval/export/event는 아직 실행 schema가 없다. DTO 금액은 최소 통화 단위 정수이며 UI는 BigInt/Intl parts로 표시한다. JSON Schema는 JSON 숫자의 의미를 다루므로 Python의 strict int와 15000.0 같은 표현 수준의 차이는 있을 수 있다.
