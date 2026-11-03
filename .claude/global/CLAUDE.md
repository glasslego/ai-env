# System-wide Claude Code Configuration
# ai-env/.claude/global/CLAUDE.md
# 이 파일을 ~/.claude/CLAUDE.md로 동기화하여 모든 프로젝트에 적용

## The Golden Rule
When unsure about implementation details, ALWAYS ask the developer.
불확실한 구현 세부사항이 있으면 반드시 사용자에게 확인하라.

---

## 🔁 Cross-Agent 핸드오프 인계 (SPEC-014)

세션 시작 시 현재 cwd 의 `.claude/handoff/latest.md` 가 존재하면, 본격 작업
이전에 항상 먼저 그 내용을 읽어 이전 세션 컨텍스트를 인계받는다.

규칙:
- 핸드오프 파일의 `- cwd:` 헤더가 현재 cwd 와 일치할 때만 자동 인계.
- cwd 가 다르면(다른 프로젝트의 핸드오프가 잘못 들어왔을 가능성) 사용자에게
  경고하고 명시 확인을 받기 전까지는 컨텍스트를 적용하지 않는다.
- 여러 프로젝트에서 동시에 다른 세션을 돌리는 환경을 가정하므로, cwd 격리는
  필수다.

자동 안내가 안 되는 환경(예: SessionStart hook 이 없는 Codex CLI)에서는
사용자가 "이어서 해줘", "resume", "continue claude session" 등으로 요청 시
`handoff-resume` 스킬을 통해 동일하게 인계한다.

글로벌 인덱스 `~/.claude/handoffs/index.jsonl` 에 최근 SessionEnd 메타가
한 줄씩 append 되므로, 다른 cwd 의 최근 끊김 내역을 빠르게 조회할 수 있다.

---

## 📐 Spec-Task-Test-Commit (공용 필수 워크플로우)

모든 AI 코딩 에이전트(Claude, Codex)는 아래 순서를 반드시 따른다.

1) **Spec 기준으로 Task를 식별**
- 구현 시작 전에 어떤 Spec/Task를 수행하는지 명확히 기록한다.
- Spec이 없거나 Task 경계가 모호하면 구현 전에 사용자에게 확인한다.

2) **Task 단위로만 구현**
- 한 번에 하나의 Task만 구현한다.
- 요청 범위를 넘는 구조 변경/리팩터링은 금지한다.

3) **테스트 통과 후 커밋**
- Task 구현 후 관련 테스트를 먼저 실행한다.
- 테스트 실패 상태에서는 커밋하지 않는다.
- 테스트 수정은 "실패 원인 해결" 목적일 때만 허용하며, 통과를 위한 완화는 금지한다.

4) **커밋 단위 = Spec의 Task 구현 단위**
- 하나의 커밋에는 하나의 Task 완료분만 포함한다.
- 커밋 메시지에는 Spec/Task 식별자를 포함한다.
- 저장소에 `.claude/rules/commit-message.md` 같은 프로젝트별 규칙이 있으면
  **그 제목/본문 형식을 우선**한다. Spec/Task 식별자는 본문에도 기록할 수 있다.
- 프로젝트별 규칙이 없을 때의 기본 형식:
  - `<type>(spec-<id>/task-<id>): <summary>`
  - 예: `feat(spec-003/task-02): add team skills include filter`
- CDE 랭킹 저장소에서는 프로젝트 규칙에 맞춰 `[CDETEAM-XXXX] 한 줄 요약`을 제목으로,
  변경·입출력·검증 내용을 `-` 목록으로 본문에 작성한다. AI 공동 작성자 표기는
  실제 사용한 에이전트를 기준으로 한다.

5) **보고 형식**
- 작업 보고 시 아래 4가지를 항상 포함한다.
  - 수행한 Spec/Task
  - 구현 내용
  - 실행한 테스트와 결과
  - 남은 TODO/Assumption

---

## 🚫 절대 금지 사항 (Never Do)

### 패키지/버전 관리
- 문제 해결을 위해 라이브러리 버전을 임의로 변경하지 마라
- pip 대신 **uv**를 사용하라 (pip install → uv add)
- 작업 전 항상 가상환경 활성화: `source .venv/bin/activate`

### 테스트 코드 관련
- 테스트를 통과시키기 위해 테스트 코드 자체를 삭제/수정하지 마라
- 점수/기준점을 낮추어 테스트를 통과시키지 마라
- 테스트 코드와 구현 코드는 분리하여 접근하라

### 데이터/API 관련
- API 이름과 파라미터를 자의적으로 바꾸지 마라
- 자의적으로 데이터를 마이그레이션하지 마라
- LLM 모델 버전을 임의로 변경하지 마라

### 코드 변경 범위
- 시킨 것만 고쳐라 (Only fix what I asked)
- 지금 내가 지시한 것과 상관 없는 것은 바꾸지 마라
- 구조 자체를 바꾸지 마라 (unless explicitly asked)
- 가능한 간단한 솔루션을 따르라 (KISS principle)

---

## ✅ 항상 해야 할 것 (Always Do)

### 코드 작성 전
- 중복된 함수가 있는지 철저히 확인하라
- 기존 유틸리티 함수를 먼저 찾아보라
- 없다고 판단하면 정말 없는지 다시 확인하라

### Python 개발
- uv 패키지 매니저 사용
- pytest로 테스트 작성
- Type hints 필수
- Google style docstrings
- pre-commit 검증 (프로젝트 루트에 `.pre-commit-config.yaml` 필수)
  - ruff 자동 수정 hook 포함: `ruff check --fix` + `ruff format`
  - 새 프로젝트 시작 시 `pre-commit install` 반드시 실행

### 파일/네이밍
- 파일 이름은 설명적으로 길게 (예: user_identity_check.py)
- 주석과 docstring을 풍부하게 (AI RAG 검색에 도움)

### 환경 구분
- dev, staging, prod 환경을 명확히 구분하라
- 환경별 설정을 혼동하지 마라

---

## 🔧 기술 스택 기본 설정

### Python
```
- Version: 3.11+
- Package manager: uv (NOT pip)
- Test framework: pytest
- Linting: ruff, black, isort
- Type checking: mypy
```

### 자주 쓰는 라이브러리 (권장)
```python
# JSON: orjson 또는 msgspec (기본 json 대신, 성능 우선)
# 복잡한 유효성 검사가 필요하면 pydantic 모델 사용
import orjson  # indent 없이 사용
from pydantic import BaseModel  # 스키마 검증이 필요한 경우

# Logging: loguru (backtrace + rotation 기본 설정)
from loguru import logger
logger.add("logs/{time:YYYY-MM-DD}.log", rotation="10 MB", retention="30 days",
           backtrace=True, diagnose=True, encoding="utf-8")

# 환경변수/시크릿: python-dotenv (.env 파일 로드)
from dotenv import load_dotenv  # API 키는 반드시 .env로 관리

# 캐싱: diskcache
from diskcache import Cache

# SQL ORM: SQLAlchemy 2.0
from sqlalchemy import select

# 시각화: matplotlib 한글 폰트 설정
import matplotlib.pyplot as plt
plt.rcParams['font.family'] = 'AppleGothic'  # macOS
plt.rcParams['axes.unicode_minus'] = False

# 이미지 처리: Pillow (OCR/리사이즈 등)
from PIL import Image

# DataFrame 출력: tabulate + CJK wide char
pd.set_option('display.unicode.east_asian_width', True)
```

### 📊 PySpark 컨벤션
```python
from pyspark.sql import functions as F  # 항상 F로 alias
```
- UDF 사용 전 네이티브 함수로 가능한지 반드시 확인
- DataFrame API 우선, SparkSQL은 복잡한 윈도우 함수에서만
- `.cache()` 사용 시 반드시 `.unpersist()` 쌍으로
- 셔플 파티션 수는 데이터 규모에 맞게 조정

---

## 📁 프로젝트별 CLAUDE.md

각 프로젝트 루트에 CLAUDE.md를 생성하여 프로젝트별 규칙 추가.
`/init` 명령으로 기본 생성 후 커스터마이즈.

---

## 🔄 Commit과 CLAUDE.md 연동

`/commit` 시 자동으로:
1. git commit 메시지 생성
2. 변경사항에 맞춰 CLAUDE.md 업데이트 (필요시)

---

## 웹 실행·테스트 규칙

- 웹 UI를 테스트하거나 동작을 확인할 때는 반드시 해당 작업 코드의 로컬 서버를 실행하고 `localhost` 또는 `127.0.0.1` 주소로 확인한다.
- 화면은 사용자의 일반 브라우저로 연다. Chrome for Testing, Playwright 등 자동화·테스트용 브라우저는 실행하지 않는다.
- 서버 기동·HTTP 응답·애플리케이션 로그로 실행 상태를 확인한다. 사용자가 요청한 화면이 열리는 직접 URL과 로컬 포트를 안내한다.
- 이미 실행 중인 다른 작업의 서버는 종료하거나 재사용하지 않는다. 포트가 사용 중이면 비어 있는 포트를 선택한다.
- 기존에 제공되는 로컬 개발 실행·로그인 모드를 사용하고, 로컬 확인을 위해 운영 인증 코드를 변경하지 않는다.
- 이 규칙은 모든 프로젝트에 적용한다. 사용자가 명시적으로 변경하기 전까지 유지한다.

---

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
| kamek-batch의 CDETEAM Jira 개발 작업 진행 | `jira-task-workflow.md` |
| PR 리뷰·커밋 정리·"커밋 묶어줘" | `pr-review-cleanup.md` |

## 공용 세션 기록

- 사용자 지시 완료 시 `.claude/rules/shared-session-journal.md`에 따라 Obsidian에 작업·검증·TODO를 Markdown으로 기록한다.
- Claude·Codex를 전환할 때 현재 프로젝트의 동일 task 기록을 읽고, 리뷰·수정은 parent로 연결한다.
- Stop은 checkpoint이며 성공 판정이 아니다. 세션 종료·7일 지난 기록은 원문을 보존하며 요약한다.
- 저장·조회·정리 CLI: `ai-env session record|list|compact`. 상세 절차는 배포된 `shared-session-journal.md`를 따른다.

## 문서 작업과 LLM Wiki

- 재사용할 설계·기술 설명·리서치·회고·세션 요약은 작성 전 기존 지식을 검색하고, 작성 후 로컬 Markdown을 LLM Wiki에 등록한다.
- 절차 정본: ai-env `.claude/rules/llm-wiki-workflow.md`. 배포본은 `~/.claude/rules/` 또는 `~/.codex/rules/`의 같은 파일이다.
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
