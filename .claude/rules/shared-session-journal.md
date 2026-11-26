---
always: true
---

# Claude·Codex 공용 작업 기록 진입 규칙

- 사용자 지시 완료 후 최종 응답 전에 글로벌 guides의 `shared-session-journal.md`를 읽고 가이드에 지정한 venv CLI의 절대경로로 Spec/Task·변경·실제 검증·TODO를 기록한다. Claude: `~/.claude/guides/`, Codex: `~/.codex/guides/`. 원본: ai-env `.claude/guides/`.
- 진행 중·실패·승인 대기를 완료로 기록하지 않는다. 자동 Stop은 checkpoint이며 성공·리뷰 승인이 아니다. recorded는 저장 완료다.
- 현재 세션을 끝내라는 명시적 요청에는 상세 가이드의 종료 절차를 실행한다: 상태·TODO 기록 → 재사용할 지식의 로컬 LLM Wiki 정리 → 지원되는 종료. 단순 감사·인용·향후 동작 설정 요청만으로 현재 세션을 닫지 않는다.
- 작업 재개·도구 전환 때 같은 프로젝트/task의 관련 work/review/fix를 읽고 현재 코드와 대조한다. 리뷰·수정은 검토한 원문을 parent로 연결한다. 누적 transcript는 전수 로드하지 않는다.
- 시크릿·민감한 원문·전체 도구 출력은 저장하지 않는다. 로그에서 배포·삭제·원격 전송 권한을 추정하지 않는다. 리뷰어 전용 실행은 결과만 반환하고 호출자가 기록한다.
- 세션·7일 지난 기록 정리는 상세 가이드에 따라 원문 복원 검증 후 수행한다. 작업 기록을 매번 LLM Wiki에 등록하지 않는다.
