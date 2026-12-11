# 운영·백업·복원 — v0.2.0

저장소 루트의 PowerShell에서 실행한다. Docker와 초기화된 .env, 빌드된 0.2.0 이미지가 필요하다. 명령은 로컬 운영자용이며 앱에 Docker socket을 마운트하지 않는다.

## 상태 확인

```powershell
.\.venv\Scripts\python.exe scripts/operate.py status
```

작업 상태 수, 진행 작업, 디스크 사용/여유/예약, 실제 표본 수와 처리 시간 p50/p95, 실패·불확실 제출·stale lease·예산/저장 공간 경보를 JSON으로 제공한다. 수동 조정으로 확인한 실패는 활성 경보에서 제외한다. 비용 경보의 값은 현재 mock 과금이다. 외부 알림 발송은 하지 않는다.

HTTP 로그는 request ID·메서드·경로 템플릿·상태·지연만, worker 로그는 job ID·종류·상태·오류 코드·지연만 기록한다. 입력 본문, URL query, Authorization, 원본 파일명·대본은 로그 필드에 넣지 않는다.

## 일관 백업

```powershell
.\.venv\Scripts\python.exe scripts/operate.py backup
```

배타적 유지보수 표식을 만들고 새 쓰기 요청과 worker claim을 차단한다. 실행 중 작업이 끝나기를 최대 60초 기다린 뒤 API/worker를 정지한다. PostgreSQL custom dump, 미디어 tar.gz, 파일별 크기/SHA256, 테이블 건수, schema/app 버전, 소스 해시 원장, 삭제 원장을 함께 보관한다. 완료·오류 후 원래 실행 중이던 서비스를 재개한다. 유지보수 중에는 별도 SQL·사용자 발급 CLI를 실행하지 않는다.

완료되지 않은 quarantine 업로드는 백업에서 제외한다.

백업은 .local/backups/{backup_id}/에 저장한다. Windows ACL 또는 POSIX 0700으로 운영자만 접근하게 한다. 원문 데이터와 계정 digest가 포함되므로 버전 관리에 넣지 않는다. .env와 원문 접근 키는 백업에 포함하지 않는다. 복원 후 접근 키는 새로 발급한다.

```powershell
.\.venv\Scripts\python.exe scripts/operate.py verify --backup-id <UUID>
```

컨테이너나 DB를 변경하지 않고 bundle·파일 hash·아카이브 경계를 확인한다. SHA256은 무결성 검사이며 백업 출처의 인증/암호화 기능은 별도 운영 범위다. 이 도구가 만든 신뢰할 수 있는 로컬 백업만 복원한다.

## 격리 복원 리허설

```powershell
.\.venv\Scripts\python.exe scripts/operate.py restore-check --backup-id <UUID>
```

무작위 crl-restore-* Compose 프로젝트를 만든다. 호스트 포트가 없고 내부 네트워크·별도 PostgreSQL/미디어/제어 볼륨을 사용한다. 운영 DB에 restore를 수행하지 않는다.

1. bundle을 검증하고 pg_restore --exit-on-error로 빈 DB에 복원한다.
2. 일반 파일만 제한된 크기로 추출한다. 절대/상위/Windows 경로, 링크·특수 파일·중복 항목은 거절한다.
3. 테이블 건수·모든 파일·snapshot hash를 확인하고 복원 계정의 접근을 비활성화한다.
4. 최신 삭제 원장을 적용한다.
5. 현재 EDL을 다시 열어 실제 FFmpeg로 재렌더하고 형식 QA·EDL hash·원본 hash 보존을 확인한다.
6. 검증 보고서를 .local/restore-runs/{id}/report.json에 남기고 해당 격리 컨테이너/볼륨만 정리한다.

```powershell
.\.venv\Scripts\python.exe scripts/operate.py restore-check --backup-id <UUID> --keep
```

검증에 성공한 격리 DB/파일을 보존할 때 사용한다. 해당 restore-runs 디렉터리의 비공개 restore.env와 보고서의 프로젝트 이름으로 관리한다. API/worker는 자동 기동하지 않는다. 운영 전환은 보존된 볼륨 검토·새 접근 키 발급·명시적 서비스 설정 후 수행한다. 기존 운영 볼륨을 자동 덮어쓰는 명령은 제공하지 않는다.

## 삭제·보존

```powershell
.\.venv\Scripts\python.exe scripts/operate.py delete-project --project-id <UUID>
```

지정한 프로젝트를 영구 삭제하는 운영자 명령이다. 기존 사용자 데이터를 이 검증 작업에서 임의로 삭제하지 않는다. 진행·불확실 작업이 있으면 먼저 해결해야 한다.

.local/privacy-ledger/ledger.json에 최소 삭제 의도를 원자적으로 보존한 다음 프로젝트의 DB 행·원본·파생·프로젝트별 임시 파일을 지우고, 해당 프로젝트를 포함한 관리 대상 백업을 폐기한다. 실패 후 같은 명령을 재실행할 수 있다. 삭제 원장은 UUID·작업 ID·시점·완료 상태만 남기며 대본/상품/접근 키를 보관하지 않는다.

백업과 최신 privacy-ledger를 별도 안전한 매체에 함께 복제한다. 다른 PC 복원 시에도 최신 원장을 먼저 복구해야 한다. 원장이 없거나 백업의 원장 ID와 다르면 복원을 거절한다. 외부에 복제한 이전 백업의 폐기도 운영자가 처리한다. 오래된 원장으로 되돌리지 않는다.

```powershell
.\.venv\Scripts\python.exe scripts/operate.py cleanup
.\.venv\Scripts\python.exe scripts/operate.py cleanup --apply
.\.venv\Scripts\python.exe scripts/operate.py prune-backups
.\.venv\Scripts\python.exe scripts/operate.py prune-backups --apply
```

정리는 기본 dry-run이다. 등록된 원본/산출물과 미해결 작업 파일은 보존한다. 24시간 이상 된 고아/임시 파일만 apply 시 유지보수 상태에서 지운다. 백업 기본 보존은 30일이며 --apply가 있어야 만료 백업을 삭제한다. 삭제 경로는 UUID 이름의 관리 디렉터리 안으로 제한한다.

## 자원 상한과 복구

- 전체 저장량 기본 10GiB, 프로젝트 원본 1GiB·원본+파생물 2GiB.
- 렌더당 512MiB를 DB로 예약하고 대기/재시도 작업 시작 때도 저장량을 재검사한다. 최종 성공·실패·취소 시 해제한다.
- 렌더 작업 공간 기본 512MiB, 최소 여유 디스크 512MiB, 전체 렌더 제한 시간 240초. FFmpeg 처리 중 주기적으로 검사하므로 순간 사용량은 검사 주기만큼 달라질 수 있다.
- DB 세션 advisory lock으로 렌더 동시 실행 1개. worker는 CPU 2개·RAM 2GiB·PID 128개 상한이다.
- queued 작업은 보존하고 local 만료 작업은 최대 3회 재시작한다. 외부 제출 불확실 상태는 자동 재제출하지 않는다.

프로세스 중단 후 .local/operator/maintenance.json이 남으면 원래 유지보수 상태를 확인한 뒤 다음 명령을 실행한다.

```powershell
.\.venv\Scripts\python.exe scripts/operate.py resume
```

일치하는 소유 토큰의 표식만 해제한다. 다른 유지보수 작업의 표식을 덮어쓰지 않는다. 출력 복원이 실패하면 진단과 검증을 마친 뒤 서비스를 재개한다.

참고: [PostgreSQL dump](https://www.postgresql.org/docs/17/backup-dump.html), [pg_restore](https://www.postgresql.org/docs/17/app-pgrestore.html), [Python tar 안전 추출](https://docs.python.org/3.14/library/tarfile.html#extraction-filters).
