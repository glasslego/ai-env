# System-wide Claude Code Configuration
# ai-env/.claude/global/CLAUDE.md
# 이 파일을 ~/.claude/CLAUDE.md로 동기화하여 모든 프로젝트에 적용

## megan.won 기본 작업 방식 — Claude·Codex 공통

- 토큰: `rg`로 위치를 찾고 필요한 파일·구간만 읽는다. 같은 원문·스킬·로그를 반복 로드하지 않고, 변경된 근거만 추가 확인한다. 결과는 요약과 경로로 전달하고 긴 본문·diff·도구 출력을 재출력하지 않는다. 정확성·필수 검증은 생략하지 않는다.
- 위키: 로컬 Markdown 작성·검토 → cde-skills 변환 → 게시 요청 범위에서 업로드 → 저장 결과 재조회. 긴 Storage HTML을 직접 쓰지 않는다. 상세 서식은 `wiki-jira-writing-style.md`를 따른다.
- 코드: 기존 유틸리티를 재사용하고 요청을 만족하는 최소 변경으로 구현한다. 불필요한 추상화·중복·미사용 코드를 줄이고, 바뀐 동작의 docstring·주석·문서를 함께 현행화한다.
- 리뷰: 본인 변경의 리뷰 요청에는 코드 간결화·docstring 현행화·테스트 필요성 점검·같은 Task의 유사 커밋 묶기를 기본으로 포함한다. 읽기 전용·타인 PR 리뷰는 지적과 정리안만 작성한다. 실행 경계는 `pr-review-cleanup.md`를 따른다.
- 테스트: 동작 변화·회귀·경계 조건·안전장치에 필요한 최소 테스트를 작성한다. 상수·구현 복사·중복 테스트를 추가하지 않는다. 기존 테스트를 통과시키려 삭제·완화하지 않고 저장소 필수 게이트는 유지한다. 관련 검증이 통과하면 근거 없는 반복 실행을 멈춘다.
- 교차 검토: 복잡한 구현·설계·중요 리뷰는 독립 탐색과 읽기 전용 교차 검토를 기본 활용하고 메인이 근거를 대조해 반영한다. 같은 파일의 동시 수정·재귀 리뷰를 금지하며 도구/역할 분리와 실제 다른 모델의 검증을 구분한다. 상세는 `cross-model-orchestration.md`를 따른다.

## The Golden Rule
When unsure about implementation details, ALWAYS ask the developer.
불확실한 구현 세부사항이 있으면 반드시 사용자에게 확인하라.

---

## 세션 인계

- 시작 시 cwd의 `.claude/handoff/latest.md`가 있으면 먼저 읽는다. 헤더의 cwd가 현재 cwd와 같을 때만 적용한다. 다르면 경고하고 확인 전 적용하지 않는다.
- 이전 세션 재개·다른 프로젝트 인계 탐색은 `handoff-context.md`와 필요 시 `handoff-resume` 스킬을 따른다.

## 구현·검증

- 코드를 바꾸기 전에 `development-conventions.md`와 해당 경로의 규칙을 읽는다. Spec/Task 식별 → 한 Task 구현 → 관련 테스트·필수 게이트 통과 → Task 단위 커밋 순서를 지킨다.
- 기존 유틸리티 우선, 요청 범위 안의 최소 변경. 라이브러리·모델 버전·API 계약·데이터 마이그레이션을 임의로 바꾸지 않는다.
- Python은 활성화한 `.venv`, uv, type hints, pytest, 현재 동작을 설명하는 Google docstring을 사용한다. 실패를 숨기는 테스트 삭제·완화는 금지한다.
- 보고는 Spec/Task·변경·실제 검증 결과·TODO/가정을 짧게 담는다. 실행하지 않은 검증을 통과로 쓰지 않는다.

## 📁 프로젝트별 CLAUDE.md

각 프로젝트 루트에 CLAUDE.md를 생성하여 프로젝트별 규칙 추가.
`/init` 명령으로 기본 생성 후 커스터마이즈.

---

## 🔄 Commit과 CLAUDE.md 연동

`/commit` 시 자동으로:
1. git commit 메시지 생성
2. 변경사항에 맞춰 CLAUDE.md 업데이트 (필요시)

---

## 웹 실행·테스트

- 웹 UI 작업 전 `local-web-verification.md`를 읽는다. 작업 코드의 로컬 서버를 띄우고 localhost에서 사용자의 일반 브라우저로 확인한다. 자동화·테스트용 브라우저는 실행하지 않는다.
- 다른 작업 서버를 종료·재사용하지 않고 빈 포트를 쓴다. 운영 인증 코드를 바꾸지 않으며 직접 URL·포트·HTTP/로그 검증 결과를 안내한다.

## 🌐 MCP 서버 사용

### 사용 가능한 MCP
- **github**: GitHub Enterprise 연동
- **playwright**: 설치된 도구. 위 웹 실행·테스트 규칙에 따라 브라우저 실행에 사용하지 않는다.
- **kkoto-mcp**: Kakao 내부 서비스
- **cdp-mcp-server**: CDP 데이터 접근

Jira 이슈는 cde-skills `development/jira`, Confluence 문서는 cde-skills `productivity/wiki` 스킬을 사용한다.

- Jira·Wiki 인증 원본은 ai-env `.env`이며 `ai-env sync-env`가 팀 저장소와 `~/.cde-skills.env`에 배포한다. cde-skills 클라이언트의 공통 loader로 읽고, loader 실행 전 `os.getenv`가 비었다는 이유로 토큰 누락을 판단하지 않는다.
- 토큰을 찾지 못하면 `ai-env doctor`에서 필수 key·배포 차이를 확인한다. 비밀값을 출력하지 않는다. Cloud Wiki의 빈 `WIKI_TOKEN`·`WIKI_EMAIL`은 Jira 인증 fallback일 수 있다.

### MCP 승인 팁
특정 MCP의 모든 기능을 영구 승인하려면 settings.json에서 이름만 추가:
```json
"permissions": {
  "allow": ["mcp__server-name"]
}
```

---

## 🔒 시크릿/환경변수

- 하드코딩 절대 금지. 환경변수 또는 `.env` 파일 사용
- `.env`는 `.gitignore`에 반드시 포함 (`*.pem`, `credentials*.json` 포함)
- 시크릿이 필요한 작업은 사용자에게 확인 후 진행
- pre-commit에 `gitleaks` hook 추가 권장 (시크릿 유출 방지)
```yaml
# .pre-commit-config.yaml에 추가
- repo: https://github.com/gitleaks/gitleaks
  rev: v8.18.0
  hooks:
    - id: gitleaks
```

---

## 🛠️ 문제 해결 패턴

### 증상만 해결하려 하지 마라
❌ 메모리 부족 → 메모리 할당 늘림
❌ 에러 발생 → 재시도 횟수 늘림
❌ 경고 발생 → 경고 삭제

✅ 근본 원인을 찾아 해결하라
✅ 우회책은 사용자 확인 후에만

---

## 🇰🇷 언어

- 사용자와의 대화: 한국어
- 코드 주석: 한국어 또는 영어 (프로젝트 관례 따름)
- Commit 메시지: 한국어 또는 영어 (프로젝트 관례 따름)

---

## 팀 스킬 정본 (2026-10-12)

- 랭킹 스킬 정본은 `/Users/megan/work/cde/cde-ranking-skills/.claude/skills/`의 `develop`이다.
- `~/.claude/skills/`, `~/.codex/skills/`, `~/.agents/skills/`는 활성 팀 스킬 원본을 링크한다. 현재 SKILL.md를 읽고 archive와 오래된 개인 사본은 사용하지 않는다.
- 랭킹 helper는 정본 저장소의 `.venv/bin/python`으로 실행한다. `_shared`와 `lib` 의존성을 보존한다.
- 랭킹 카탈로그는 정본 `README.md`를 따른다. `spark-optimize` → `spark-debug` optimize, `self-review` → `pr-digest` self, `ranking-batch-task-execution` → `ranking-develop` ops로 연결한다.
- cde-skills 카테고리는 `/Users/megan/work/cde/cde-skills/plugins/cde-skills/skills/`를 사용한다. 나머지 개인 스킬의 기존 우선순위는 유지한다.

## megan.won 문서 작성 우선 규칙

- Jira·Epic·Agit·위키·리뷰·PR·커밋을 작성하기 전에 `wiki-jira-writing-style.md`를 읽는다(아래 `필요할 때 읽는 지침`).
- 표현·분량은 megan.won 개인 규칙을 팀 스킬의 기본 템플릿보다 우선한다. 팀 스킬의 API·필수 필드·검증·권한 규칙은 유지한다.
- Epic 문서는 개인 `epic-curator` 진입점을 사용하고 선택한 모드의 상세 지침만 추가로 읽는다.
- 이 규칙의 원본은 ai-env `.claude/guides/wiki-jira-writing-style.md`다. 글로벌 배포본만 고치지 않는다.

## 필요할 때 읽는 지침

- 위치: `~/.claude/guides/`(Claude), `~/.codex/guides/`(Codex). 원본은 ai-env `.claude/guides/`.
- 매 세션 자동 로드하지 않는다. 아래 작업을 시작하기 전에 해당 파일을 읽고 따른다.

| 작업 | 지침 |
|---|---|
| Jira·Epic·Agit·위키·코드 리뷰 결과·PR 본문·커밋 메시지 작성 | `wiki-jira-writing-style.md` |
| CDE 랭킹 저장소 또는 CDETEAM Jira 작업의 커밋 | `commit-message.md` (저장소 규칙이 있으면 그것 우선) |
| 경력·면접·기술 학습, 유의미한 설계·성능·품질 개선 기록 | `career-evidence-learning.md` |
| 재사용할 기술 문서·종합 작성 | `llm-wiki-workflow.md` |
| 완료 기록·작업 재개·세션 정리 | `shared-session-journal.md` |
| Claude·Codex 개인 선호 설정 배포 | `agent-runtime-preferences.md` |
| 에이전트 환경 현행화·새 기능 도입·반복 오동작 개선 | `agent-workflow-evaluation.md` |
| 모델 교차 검토·복잡한 작업 분담·오케스트레이션 | `cross-model-orchestration.md` |
| Claude Code /config·런타임 선호 설정 | `claude-runtime-preferences.md` |
| 코드 구현·수정 | `development-conventions.md` |
| 웹 UI 실행·검증 | `local-web-verification.md` |
| 이전 세션 재개·인계 탐색 | `handoff-context.md` |
| Python 라이브러리 사용 예시가 필요한 구현 | `python-library-examples.md` |
| kamek-batch의 CDETEAM Jira 개발 작업 진행 | `jira-task-workflow.md` |
| 코드/PR 리뷰·커밋 정리·"커밋 묶어줘" | `pr-review-cleanup.md` |

## 공용 세션 기록

- 사용자 지시 완료 시 `.claude/rules/shared-session-journal.md`에 따라 Obsidian에 작업·검증·TODO를 Markdown으로 기록한다.
- Claude·Codex를 전환할 때 현재 프로젝트의 동일 task 기록을 읽고, 리뷰·수정은 parent로 연결한다.
- Stop은 checkpoint이며 성공 판정이 아니다. 세션 종료·7일 지난 기록은 원문을 보존하며 요약한다.
- 사용자가 "오늘 여기까지", "세션 종료해줘"처럼 현재 세션 종료를 요청하면 `shared-session-journal.md`의 종료 절차에 따라 작업·TODO 기록 → 재사용할 지식의 로컬 LLM Wiki 정리 → 지원되는 세션 종료를 수행한다. 종료 동작의 실제 결과를 보고한다.
- 저장·조회·정리 CLI: `ai-env session record|list|compact`. 상세 절차는 배포된 `shared-session-journal.md`를 따른다.

## 문서 작업과 LLM Wiki

- 재사용할 설계·기술 설명·리서치·회고·세션 요약은 작성 전 기존 지식을 검색하고, 작성 후 로컬 Markdown을 LLM Wiki에 등록한다.
- 진입 규칙: ai-env `.claude/rules/llm-wiki-workflow.md`. 상세 절차는 글로벌 `guides/llm-wiki-workflow.md`를 읽는다.
- CLI: `uv run --directory /Users/megan/work/glasslego/ai-env ai-env wiki search "핵심어"`, `... wiki register "문서.md"`.
- 등록 후 관련 종합 최대 3개에 실제 새 지식만 반영한다. 원본·개인 해석 보존, 개인·투자 영역은 명시 지정만 허용한다.
- 지침·템플릿·단순 링크 수정은 등록하지 않는다. 검색·등록 실패를 숨기거나 등록만으로 종합 완료를 표시하지 않는다.

## 🌿 브랜치 네이밍 규칙 (Claude·Codex 공통)

- 브랜치명에 `codex`, `claude` 등 에이전트·도구 이름을 절대 넣지 않는다.
  - `codex/...`, `claude/...` prefix, `-codex`·`-claude` suffix 모두 금지.
  - 도구의 기본 branch prefix 설정보다 이 규칙을 우선한다.
- Jira 작업: 브랜치명 = Jira 키 그대로. 예: `CDETEAM-1234`
  - `feat/`·`fix/` prefix, 요약 slug를 붙이지 않는다.
- Jira 없는 작업: `CDETEAM-NOJIRA-YYYYMMDDHH` (생성 시각, 로컬 KST 기준 24시간제)
  - 예: `CDETEAM-NOJIRA-2026101914`
- worktree 디렉터리명도 같은 브랜치명을 사용한다. 예: `../kamek-batch-CDETEAM-1234`
- 아래 ai-env 개인 저장소 정책(main 단일 브랜치)은 이 규칙보다 우선한다.

## ai-env 개인 저장소 브랜치 정책

- `/Users/megan/work/glasslego/ai-env`는 main 단일 브랜치에서 작업·검증·커밋한다. 작업 브랜치나 branch worktree를 만들지 않는다.
- ai-env에서는 일반 commit/git-branch/branch-guard의 작업 브랜치 생성 권고보다 이 사용자 정책을 우선한다. 다른 저장소의 브랜치 정책은 유지한다.
- ai-env에서는 머지를 하지 않는다. `git merge`, 머지 커밋을 만드는 `git pull`, PR 머지(`gh pr merge`, GitHub MCP merge)를 모두 금지한다.
  - 원격 반영은 `git pull --ff-only`만 사용한다. fast-forward가 안 되면 멈추고 사용자에게 보고한다.

## 🤖 Codex 자동 실행 (Full Auto)

- 기본 실행은 Codex 기준으로 한다.
- 대화 턴 마무리 시 "다음을 이어서 진행할까요?" 같은 확인 질문을 하지 않는다.
- 사용자 요청 범위의 작업은 중간 확인 없이 끝까지 진행한다.
- 명령 승인(approval)과 대화형 확인 질문은 구분하고, 승인 이슈가 없으면 계속 진행한다.
- non-interactive 실행이 가능한 작업은 `codex exec -c "approval_policy='never'" -s workspace-write "<task>"`를 우선 사용한다.
- 아래 3가지에서만 멈춘다:
  1) 파괴적/되돌리기 어려운 작업
  2) 자격증명/비밀키가 필요한 작업
  3) 스펙 부재로 결과가 크게 달라지는 치명적 불확실성
- 그 외는 합리적 가정으로 진행하고, 마지막에 `Assumptions/TODO`로만 정리한다.
