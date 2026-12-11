# 상품 영상 작업실

React/TypeScript/Vite로 프로젝트·상품/claim·원본/권리·모의 작업/비용 화면을 제공한다. 실행 주소는 http://127.0.0.1:8011 이다.

- src/App.tsx: 연결·프로젝트 선택/생성.
- src/Workspace.tsx: 프로젝트 자료 조회·변경 충돌·작업 polling.
- src/panels.tsx: 근거/권리 검토, 업로드·미리보기, 작업/비용 정리.
- src/components.tsx: 연결·생성·모달·상태 공통 UI.
- src/api.ts: 생성 타입을 사용하는 API client·오류 정규화·정수 금액 표시.
- src/styles.css: 한국어 로컬 산세리프·반응형·포커스·명암.
- vite.config.ts: 로컬 개발 /api proxy.

루트에서 npm run web:dev, web:build, web:typecheck, web:utils를 실행한다. 개발 서버는 8011을 사용하므로 Compose web을 정지한 뒤 실행한다. 실제 서비스 이미지는 정적 production build와 비루트 Nginx를 사용한다.

접근 키는 메모리에만 보관하며 브라우저 저장소/URL에 넣지 않는다. 원본 preview는 인증된 Blob을 사용하고 URL을 해제한다. 화면/접근성 검사는 루트 scripts/run_e2e.py로 실행한다.

src/EditorPanel.tsx가 수동 씬·자막·전사·EDL·undo/redo를 제공한다. 미저장 초안은 탭을 바꾸어도 메모리에 보존한다. 프로젝트 전환/새로고침 전에는 저장해야 한다.

src/ReviewPanel.tsx가 단계 승인·로컬 렌더·검수 프록시·최종 다운로드를 제공한다. 내레이션 글은 자동 음성 변환되지 않으며 업로드 음성을 선택해야 한다. 외부 생성/STT/TTS·분석 후보는 후속이다. 모의 연결 성공을 영상 생성으로 표시하지 않는다.
