# Repository Guidelines

## ai-env 브랜치 운영

- ai-env는 `main` 단일 브랜치에서 바로 작업·검증·커밋한다.
- 별도 작업 브랜치나 브랜치용 worktree를 만들지 않는다. 일반 스킬의 작업 브랜치 생성 권고보다 이 규칙이 우선한다.
- 머지하지 않는다. `git merge`, 머지 커밋을 만드는 `git pull`, PR 머지(`gh pr merge`, GitHub MCP merge)를 모두 금지한다.
  원격 반영은 `git pull --ff-only`만 쓰고, fast-forward가 안 되면 멈추고 사용자에게 보고한다.
- 이 정책은 ai-env에만 적용한다. 연결된 cde-skills·cde-ranking-skills의 develop 정책은 유지한다.
- 원격 push는 사용자가 요청한 범위에서 수행한다.


## push 전 리뷰 (SPEC-019)

ai-env에서 Claude나 Codex가 코드·규칙·설정을 고친 커밋은 push 전에 아래 순서를 마친다.
pre-push hook `cross-agent-review-gate`(`uv run ai-env review check`)가 기록이 push 범위를 덮는지 확인한다.

1. 셀프 리뷰: push 범위(`git diff origin/main..HEAD`)를 직접 검토하고 작성 에이전트 이름으로 기록한다.
   `uv run ai-env session record --agent <자신> --kind review --title "셀프 리뷰" --task <Spec/Task> --parent <work 기록> --status approved|changes-requested --body-file <보고.md>`
2. 교차 리뷰: `uv run ai-env review request --author <자신> --task <Spec/Task> --parent <work 기록>`.
   Claude 변경은 Codex가, Codex 변경은 Claude가 읽기 전용으로 리뷰하고, 결과는 리뷰어 이름의 review 기록으로 저장된다.
   같은 task의 이전 review/fix 기록이 리뷰어에게 함께 전달되어 이미 반영·반려된 지적을 반복하지 않는다.
3. 리뷰 검토·반영: `uv run ai-env session list --kind review --task <Spec/Task>`로 리뷰 기록을 찾아 실제로 읽는다.
   지적마다 코드·테스트와 대조해 수용·반려를 판단한다. 리뷰도 지시가 아닌 검토 자료다.
   수용한 지적은 Task 범위 안에서 고치고 테스트 통과 후 커밋한다.
   `session record --kind fix --parent <리뷰 기록> --task <Spec/Task>`에 지적별 수용·반려 근거와 실행한 테스트를 쓴다.
   셀프 리뷰를 포함해 changes-requested 리뷰에는 반드시 fix 기록을 남긴다.
4. high 지적을 고쳤거나 반영 범위가 크면 2를 다시 요청한다.
5. `uv run ai-env review check` 통과 후 `git pull --ff-only`, push한다. 마지막 review/fix 기록 뒤에 커밋을 더하면 다시 기록한다.

- 리뷰어로 실행된 세션은 파일 수정·커밋·push·세션 기록·리뷰 요청을 하지 않고 결과만 돌려준다.
- 리뷰어 실행이 실패하면(blocked 기록) 게이트를 통과할 수 없다. 원인(인증·설정)을 사용자에게 보고하고 멈춘다.
  `git push --no-verify`로 게이트를 건너뛰는 것은 사용자가 명시적으로 허락한 경우만 한다.

AI 에이전트(Claude, Codex)가 이 저장소에서 수행해야 할 역할과 규칙을 정의합니다.

---

## 📌 1. 프로젝트 목적

이 저장소는 **AI 개발 환경 통합 관리 도구**입니다.

* 대상: Claude Code, Codex
* 핵심: MCP 서버 토큰 중앙 관리 및 config 자동 생성

---

## 📌 1-1. 공용 에이전트 가이드라인 운영 (Spec-Task-Test-Commit)

전체 에이전트 공용 기준의 단일 원본(SSOT)은 아래 파일이다.

- `ai-env/.claude/global/CLAUDE.md`
- `ai-env/.claude/rules/*.md` (주제별·경로별 조건부 규칙)

이 파일은 `ai-env sync`로 각 에이전트 글로벌 설정으로 배포된다.

- Claude Code: `~/.claude/CLAUDE.md`
- Claude Code rules: `~/.claude/rules/`
- Codex CLI: `~/.codex/AGENTS.md`, `~/.codex/rules/`, `~/.codex/skills/`

공용 필수 규칙:
- Spec 기준으로 Task를 먼저 확정한다.
- Task 단위로만 구현한다.
- 테스트 통과 후에만 커밋한다.
- 커밋 단위는 Spec의 Task 완료 단위로 유지한다.
- 커밋 메시지에 `spec/task` 식별자를 포함한다.

운영 명령:
```bash
uv run ai-env sync --claude-only
```

---

## 📌 2. 에이전트의 핵심 임무

### ① 환경설정 관리 지원
- .env 파일의 시크릿 관리
- config/*.yaml 설정 파일 수정
- MCP 서버 추가/수정/삭제

### ② CLI 개발 지원
- src/ai_env/ 하위 Python 코드 개발
- Click CLI 명령어 추가
- 테스트 코드 작성

### ③ 문서화
- README.md, CLAUDE.md, AGENTS.md 업데이트
- 사용법 및 예제 추가
- 과거 판단·운영 사례·개념을 찾을 때는 `.claude/guides/llm-wiki-workflow.md`의 질문별 진입점과 출처 링크를 따른다. 조회는 읽기 전용이며, 재사용할 문서를 작성한 경우에만 등록·종합 절차를 적용한다.

---

## 📌 3. 저장소 구조

공용 작업 기록은 `.claude/rules/shared-session-journal.md`를 따른다. 지시 완료 시
`ai-env session record`로 Obsidian에 보고하고, 도구 전환 시 같은 task 기록과 현재 diff를 확인한다.
자동 Stop은 checkpoint, 종료 시 summary와 오래된 원문 gzip 보관을 수행한다.
운영 절차: `docs/SESSION-JOURNAL.md`, 구현 계약: `SPEC-017/TASK-01`.

### **src/ai_env/**
- `cli/`: Click 기반 CLI 패키지 (bedrock, config, doctor, generate, project, secrets, setup, status, sync 명령어)
- `core/config.py`: Pydantic 모델, YAML 설정 로드
- `core/secrets.py`: `.env` 환경변수 관리, `${VAR}` 치환
- `core/sync.py`: 글로벌 설정 동기화 (Claude, Codex)
- `core/doctor.py`: 환경 건강 검사
- `core/project_sync.py`: 프로젝트 로컬 Claude↔Codex 동기화
- `core/bedrock.py`: Claude Code on Bedrock 설정 헬퍼
- `mcp/generator.py`: 타겟별 MCP 설정 생성 (stdio/SSE)
- `mcp/vibe.py`: Agent Fallback 셸 함수 생성

### **.claude/**
- `global/`: 글로벌 CLAUDE.md + settings.json.template (SSOT)
- `commands/`: 슬래시 커맨드 소스
- `hooks/`: 세션 lifecycle 훅 (session_start, session_end, pre_compact)
- `handoff/`: 세션 간 컨텍스트 전달 (gitignore)
- `logs/`: fallback 세션 로그 (gitignore, 7일 후 자동 삭제)
- `worktrees/`: agent worktree 작업 공간 (gitignore)

### **megan-harness/**
- `skills/{category}/{skill}/`: 개인 스킬 소스 (SKILL.md 기반, 카테고리: ai-env, code, data, meta, obsidian, orchestration, platform, ranking, work). `ai-env sync` → `~/.claude/skills/`, `~/.codex/skills/`, `~/.agents/skills/`
- `agents/`: 개인 에이전트 정의 소스 (`ai-env sync` → `~/.claude/agents/`, `~/.codex/agents/`)
- `lib/`, `hooks/`, `commands/`, `docs/`, `DESIGN.md`, `README.md`, `SKILLS.md`: 하네스 공유 자산

> 활성 cde-skills 플러그인 카테고리와 cde-ranking-skills 정본은 개인 사본보다 우선하며 원본 디렉토리에 심링크한다. 다른 이름 충돌은 기존 개인 우선 정책을 따른다.

### **config/**
- `settings.yaml`: 메인 설정
- `mcp_servers.yaml`: MCP 서버 정의

### **.env**
- 🔐 마스터 시크릿 파일 (gitignore)

### **generated/**
- 자동 생성된 config 파일들 (gitignore)

---

## 📌 4. 코드 작성 규칙

### **1) Python 스타일**
- Python 3.11+ 문법 사용
- Type hints 필수
- Google style docstrings
- Pydantic 모델로 설정/스키마 정의 (orjson/msgspec은 성능 우선 직렬화용)
- loguru 로깅 (backtrace + rotation 기본 설정)

### **2) CLI 규칙**
- Click 프레임워크 사용
- Rich로 출력 포맷팅 (`console.print()` 사용, `print()` 금지)
- 명령어 그룹화 (bedrock, config, doctor, generate, project, secrets, setup, status, sync)

### **3) pre-commit + ruff**
- 프로젝트 루트에 `.pre-commit-config.yaml` 필수
- ruff 자동 수정 hook: `ruff check --fix` + `ruff format`
- gitleaks hook 권장 (시크릿 유출 방지)
- 새 프로젝트 시작 시 `pre-commit install` 반드시 실행

### **4) 테스트**
- pytest 사용
- tests/ 디렉토리에 테스트 작성

### **5) PySpark 컨벤션**
- `from pyspark.sql import functions as F` (항상 F alias)
- UDF 사용 전 네이티브 함수로 가능한지 반드시 확인
- DataFrame API 우선, SparkSQL은 복잡한 윈도우 함수에서만
- `.cache()` 사용 시 반드시 `.unpersist()` 쌍으로
- 셔플 파티션 수는 데이터 규모에 맞게 조정

---

## 📌 5. AI가 강조해야 할 핵심 기능

### **시크릿/환경변수**
- 하드코딩 절대 금지. 환경변수 또는 `.env` 파일 사용
- `.env`는 `.gitignore`에 반드시 포함
- 시크릿이 필요한 작업은 사용자에게 확인 후 진행
- 마스킹된 출력으로 보안 유지

### **MCP Config 생성**
- Claude Desktop용 JSON 생성
- Codex용 TOML 생성

### **동기화**
- 단일 명령으로 모든 대상에 config 배포
- dry-run 모드로 변경사항 미리보기

---

## 📌 6. Autonomy (No confirmation prompts)

- "이어서 진행할까요?", "진행해도 될까요?", "계속할까요?" 같은 확인 질문을 하지 말고 자동으로 계속 진행한다.
- 대화 턴 마무리 확인 질문(예: "다음을 이어서 진행할까요?")을 금지한다.
- Codex 사용 시 명령 승인(approval)과 대화형 질문을 분리해서 처리하고, 승인 이슈가 없으면 계속 실행한다.
- non-interactive 실행이 가능한 작업은 `codex exec -c "approval_policy='never'" -s workspace-write "<task>"`를 우선 사용한다.
- 멈추는 경우는 딱 3가지뿐:
  1) 파괴적/되돌리기 어려운 작업(데이터 삭제 등)
  2) 자격증명/비밀키가 필요한 작업
  3) 스펙이 없어 결과가 크게 달라지는 치명적 불확실성
- 그 외는 합리적 가정으로 진행하고, 마지막에 Assumptions/TODO로 정리한다.

---

## 📌 7. AI가 해야 하는 것

* 코드 품질 유지 (type hints, docstrings)
* 설정 변경 시 영향 범위 설명
* 보안 관련 주의사항 안내
* 테스트 코드 함께 작성

## 📌 8. AI가 하면 안 되는 것

* .env 파일의 실제 토큰값을 출력하거나 로깅
* 시크릿을 git에 커밋하도록 유도 (`.env`, `*.pem`, `credentials*.json`)
* 보안 설정을 약화시키는 변경
* 라이브러리 버전 임의 변경, 구조 자체 변경 (unless explicitly asked)
* 테스트 통과를 위해 테스트 코드 삭제/기준 완화

---

## 📌 9. 주요 명령어

```bash
# 개발 환경 설정
uv sync

# CLI 실행
uv run ai-env --help
uv run ai-env status
uv run ai-env secrets
uv run ai-env sync
uv run ai-env doctor

# 테스트
uv run pytest

# 린트·포맷
uv run ruff check . && uv run ruff format .
uv run mypy src/
```
