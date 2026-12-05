---
id: SPEC-014
title: Cross-Agent 핸드오프 — Claude 세션 종료 → Codex 이어작업 (cwd 격리)
status: implemented
created: 2026-04-30
updated: 2026-12-05
---

# SPEC-014: Cross-Agent 핸드오프 (cwd 격리)

## 1. 배경

Claude Code 세션이 rate-limit 또는 다른 사유로 끊기면 사용자가 같은 디렉토리에서
Codex CLI 를 띄워 이어 작업하고 싶다. 현재는 다음과 같은 한계가 있다.

- `claude --fallback` wrapper 안에서만 자동 핸드오프 (즉 사용자가 일반 `claude` 로
  실행한 경우에는 종료 시 컨텍스트가 휘발).
- Codex 가 cwd 의 `.claude/handoff/latest.md` 의 존재를 알 방법이 없음.
- 여러 프로젝트의 세션이 동시에 돌고 있을 때 (예: A 프로젝트 Claude + B 프로젝트
  Codex 가 동시 진행) 핸드오프가 섞일 위험이 있음.

## 2. 목표

1. **Claude 세션 종료 시 자동 핸드오프 작성** — `--fallback` 사용 여부와 무관하게,
   `SessionEnd` hook 이 cwd 메타데이터를 포함한 핸드오프 파일을 항상 남긴다.
2. **Codex 가 같은 cwd 에서 인계받아 이어작업** — Codex 가 자기 cwd 의
   `.claude/handoff/latest.md` 를 자동/수동으로 읽고 이어작업.
3. **Multi-project 격리** — 핸드오프 파일은 프로젝트 루트의 `.claude/handoff/`
   하위에만 저장. 다른 프로젝트 cwd 에서 시작한 Codex 가 잘못된 핸드오프를 잡지
   않도록 cwd 검증 필수.
4. **Global registry** — 사용자가 다른 머신/터미널에서 "최근 어디서 Claude 세션이
   끊겼나?" 를 빠르게 찾을 수 있도록 `~/.claude/handoffs/index.jsonl` 에 한 줄
   메타 append.

## 3. Acceptance Criteria

### AC-1 (cwd 메타데이터)
- `.claude/hooks/session_end.sh` 가 작성하는 `.claude/handoff/latest.md` 의 헤더에
  `cwd: <abs-path>` 라인이 포함된다.

### AC-2 (글로벌 인덱스)
- `SessionEnd` 마다 `~/.claude/handoffs/index.jsonl` 에 한 줄 JSON append:
  `{"ts": "...", "cwd": "...", "branch": "...", "session_id": "...", "handoff_path": "..."}`
- 이 파일이 100MB 를 넘지 않도록 직접 truncate 정책은 두지 않음 (jsonl 한 줄당
  ~200B → 약 50만 세션). 별도 cleanup 은 후속 SPEC.

### AC-3 (Codex 인계 스킬)
- `megan-harness/skills/ai-env/handoff-resume/SKILL.md` 추가. 트리거: "이어서 해줘",
  "resume", "continue claude session", "이전 세션 이어".
- 동작: 현재 cwd 의 `.claude/handoff/latest.md` 존재 확인 → frontmatter 의 `cwd:`
  가 현재 cwd 와 일치하는지 검증 → 본문을 출력하고 작업 재개.
- cwd 불일치 시 경고 후 사용자 확인 후에만 진행.

### AC-4 (글로벌 안내)
- `.claude/global/CLAUDE.md` 에 "세션 시작 시 cwd 의 `.claude/handoff/latest.md`
  를 발견하면 항상 먼저 읽고 이어작업한다" 정책 추가.
- 이 파일은 ai-env sync 시 `~/.codex/AGENTS.md` 로도 동기화되어 Codex 도 규칙을
  인지한다.

### AC-5 (회귀)
- 기존 SessionEnd 동작 (ai-agent-log 요약, archive 이동) 보존.
- ai-env 테스트는 모두 통과.

## 4. Non-Goals

- 자동으로 Codex 를 띄우거나 명령을 실행하지 않음 (사용자가 직접 Codex 를 시작).
- 글로벌 인덱스의 자동 cleanup / TTL 은 별도 작업.
- transcript 전체를 핸드오프에 포함하지 않음 (요약 + git 상태 + 마지막 user
  메시지만).

## 5. Tasks

- [x] H-1: SPEC-014 작성 (본 문서)
- [x] H-2: `.claude/hooks/session_end.sh` 강화 — cwd 메타 + 글로벌 인덱스
- [x] H-3: `megan-harness/skills/ai-env/handoff-resume/SKILL.md` 추가
- [x] H-4: 글로벌 CLAUDE.md 정책 + 검증 + 커밋

## 6. 검증

```bash
# session_end hook 직접 실행 (mock stdin)
echo '{"session_id":"test123","transcript_path":""}' | bash .claude/hooks/session_end.sh

# 결과 검증
head -5 .claude/handoff/latest.md           # cwd: <abs-path> 포함
tail -1 ~/.claude/handoffs/index.jsonl       # 한 줄 JSON

# Codex 에서 트리거 확인
# (수동) Codex CLI 시작 → "이어서 해줘" → handoff-resume 스킬 발동 확인
```

### TASK-02 — 한 요청으로 검증·교차 리뷰·인계 연결

- 공통 `agent-workflow` 스킬이 기존 테스트·교차 리뷰·세션 기록을 연결한다. 같은 범위에서 완료한 리뷰는 재사용하며 이미 재개를 요청한 같은 작업은 다시 확인하지 않는다.
- 도구 전환 직전에 남긴 명시적 체크포인트는 SessionEnd 자동 요약보다 우선한다. 기존 자동 요약과 종료 인덱스는 유지한다.
- 필수 검증: 명시적 체크포인트 보존, 표시 없는 요약의 기존 교체, 종료 인덱스 생성, Claude·Codex 회사/개인 스킬과 훅 배포본 대조.
- 배포·push·Jira/Confluence 변경은 요청 범위를 따른다. 계정·모델 자동 전환과 같은 체크아웃에 여러 쓰기 작업을 여는 기능은 이 Task에 포함하지 않는다.

### TASK-03 — ai-env 정본 변경 시 글로벌 자동 배포

- 로컬 main 커밋과 fast-forward pull 이후 관리 자산의 Git 트리를 대조한다. 지침, 선호, 개인 자산을 각각 마지막 성공 상태와 비교한다.
- 미커밋 원본은 배포하지 않고 다음 실행에서 다시 검사한다. 기존 팀 링크와 프로필 설정을 보존하고, 환경변수·MCP·모델·인증·권한·훅 이벤트 등록은 기존 배포 경로로 처리한다.
- 검증: 초기 배포, 재실행 무변경, 단일 범위 변경, 미커밋 보류와 실패 재시도, 실제 Git post-commit·fast-forward 훅 호출.

## TASK-final-approval — 작업 단위 인계와 최종 승인

구현부터 검증까지 위임된 개발 작업은 기존 작업 기록과 상대 모델의 읽기 전용 리뷰를 사용한다. 담당 작업의 로컬 변경과 검증을 진행하고, 마지막에 승인할 대상과 정확한 HEAD를 보고한다. 중단·재개는 체크아웃, 브랜치, HEAD, Task, 관련 기록을 대조한다.

상대 도구에 남길 메시지는 `session record --kind handoff --to <agent> --task <id>`로 저장한다. 수신자는 `session list --to <agent> --task <id>`로 같은 저장소의 해당 Task 메타데이터만 조회한다. 필요한 본문만 `session show`로 읽는다. 열린 세션에 자동으로 새 턴을 주입하는 기능은 포함하지 않는다.
