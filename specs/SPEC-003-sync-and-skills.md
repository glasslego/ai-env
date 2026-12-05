---
id: SPEC-003
title: Claude Global Sync & Skills Management
status: implemented
created: 2025-06-01
updated: 2026-12-05
---

# SPEC-003: Claude Global Sync & Skills Management

## 1. 개요

`ai-env sync`는 ai-env 저장소의 원본을 Claude Code(`~/.claude`)와 Codex(`~/.codex`)에 배포한다.
구현은 `src/ai_env/core/sync.py`, CLI는 `src/ai_env/cli/sync_cmd.py`다.

- 단일 소스: ai-env 저장소가 두 에이전트 글로벌 설정의 유일한 원본이다.
- 시크릿은 `${VAR}` 치환으로 분리하고, `--dry-run`으로 쓰기 없이 확인한다.

## 2. 동기화 대상

### 2.1 Claude (`sync_claude_global_config`)

| 원본 | 대상 | 방식 |
|------|------|------|
| `.claude/global/CLAUDE.md` | `~/.claude/CLAUDE.md` | 파일 복사 |
| `.claude/global/settings.json.template` | `~/.claude/settings.json`, `settings.enterprise.json` | `${VAR}` 치환 + 개인 선호 병합, cmux 끄면 cmux 훅 제거 |
| `generate_claude_user_mcp_servers()` | `~/.claude.json` top-level `mcpServers` | 머지 |
| `.claude/global/settings.personal.json.template` | `~/.claude-personal/settings.json` | 치환 후 생성 |
| `.claude/commands/` | `~/.claude/commands/` | `.md`만 복사 |
| `.claude/rules/`, `.claude/guides/` | `~/.claude/rules/`, `guides/` | 디렉토리 복사 |
| `.claude/agents/` + `megan-harness/agents/` | `~/.claude/agents/` | 평탄화 복사 |
| `.claude/hooks/` | `~/.claude/hooks/` | 복사 + `.sh` 실행 권한, cmux 조건부 |
| 스킬 소스(3장) | `~/.claude/skills/` | 병합 |

`~/.claude-personal/`은 위 공용 자산을 `~/.claude/`에 대한 심링크로 재사용한다.

### 2.2 Codex (`sync_codex_global_config`)

| 원본 | 대상 |
|------|------|
| `.claude/global/CLAUDE.md` + rules 경로 인덱스 | `~/.codex/AGENTS.md` |
| `.claude/rules/` + `.codex/rules/*.rules` | `~/.codex/rules/` (실행 정책은 rules 미러 뒤에 복사) |
| `.claude/guides/` | `~/.codex/guides/` |
| `.claude/hooks/` + `.codex/hooks/` | `~/.codex/hooks/` + 생성한 `hooks.json` |
| 스킬 소스(3장) | `~/.codex/skills/`, `~/.agents/skills/` (frontmatter 정규화) |
| `.claude/commands/` | `~/.codex/commands/` (참조용 MD 트리) |
| `.claude/agents/` + `megan-harness/agents/` | `~/.codex/agents/` |
| `.claude/project-profile.yaml` | `~/.codex/project-profile.yaml` |

`~/.codex-personal/`은 별도 `auth.json`만 두고 공용 자산은 `~/.codex`를 미러한다.

### 2.3 rules

- Claude는 `paths` frontmatter로 rule을 조건부 로드한다. `globs`는 해석하지 않는다.
- Codex는 자동 로딩이 없으므로 `AGENTS.md`에 파일별 적용 경로 인덱스를 넣는다.

## 3. 스킬 정책

### 3.1 소스와 수집 순서 (`_collect_skill_sources`)

1. 개인: `megan-harness/skills/**/<skill>/` (카테고리 무관 재귀)
2. 항상 포함: `ALWAYS_TEAM_SKILLS = ("cde-skills", "cde-ranking-skills")`. `--skills-exclude`로만 제외한다.
3. 선택: `--skills-include`/`--skills-exclude`/`--skills-all`을 주면 나머지 `cde-*skills` 심링크도 스캔한다.

- 이름이 겹치면 먼저 수집한 개인 스킬이 이긴다.
- 활성 팀 정본(랭킹 `.claude/skills/`, `cde-skills/plugins/cde-skills/skills/`)은 개인 사본을 교체한다.
- 랭킹 정본에 통합 스킬이 있으면 옛 별칭(`spark-optimize`, `self-review`, `ranking-batch-task-execution`)은 배포하지 않는다.
- `cde-ranking-skills`가 develop이 아닌 브랜치면 develop 기준으로 rebase한 worktree를 쓴다.

### 3.2 팀 저장소 레이아웃 (`_resolve_team_skill_root`)

`.claude/skills/` → `skills/` → `plugins/*/skills/` → 루트 순서로 찾는다.
`SKILL.md`가 있고 `.`·`_`로 시작하지 않는 디렉토리만 스킬로 본다.

### 3.3 배포 (`_sync_skills_merged`)

- 활성 팀 정본은 복사하지 않고 심링크로 건다.
- 나머지는 `safe_copy_skill_tree()`로 복사한다. 캐시·`.venv`·큰 생성 산출물은 제외한다.
- 현재 소스에 없는 스킬은 대상에서 지운다. `.`·`_`로 시작하는 디렉토리는 보존한다.

## 4. sync 흐름

| 옵션 | 동작 |
|------|------|
| `--preferences-only` | Claude·Codex 개인 선호만 병합. 다른 범위 옵션과 함께 쓸 수 없음 |
| `--instructions-only` | `sync_agent_instructions()`: CLAUDE.md/AGENTS.md, rules, guides만 배포 |
| `--skills-only` | 스킬만 `~/.claude`, `~/.codex`, `~/.agents`에 배포 |
| `--claude-only` | 글로벌 설정만, MCP 생성 생략 |
| `--mcp-only` | MCP 생성만, 글로벌 설정 생략 |

기본 흐름은 다음과 같다.

1. 팀 스킬 옵션이 있으면 팀 저장소를 develop에서 `git pull --ff-only`한다.
2. `.env`가 있으면 `sync_env_files()`로 팀 저장소 `.env`를 배포한다.
3. 활성 MCP 서버의 필수 환경변수 누락을 경고한다.
4. `sync_claude_global_config()`, `sync_codex_global_config()`를 실행한다.
5. `MCPConfigGenerator.save_all()`로 MCP 설정을 저장한다 (SPEC-002).
6. `.env.example`을 다시 생성한다.

## 5. 전역 rules 확장 Task (2026-09-29)

- [x] Task-global-rules: kamek-batch의 7개 rule을 ai-env SSOT로 이관하고,
  Claude/Codex team·personal 프로필 전체에 동기화한다.
- 검증: Claude native rules 복사, Codex rules 미러 + AGENTS.md 인덱스,
  personal 프로필 심링크를 pytest로 확인한다.

## itembox KASS 전환 (TASK-itembox-kass)

- 운영·sandbox KASS 스킬 자격증명은 ai-env 원본에서 팀 checkout과 플러그인 공용 fallback에 배포한다. 기존 사용자 정의 인증 보존과 파일 모드 0600은 유지한다.

## TASK-team-refresh — 팀 스킬 정기 갱신

매일 09:00 KST에 두 팀 저장소의 origin/develop을 확인한다. develop 체크아웃은 fast-forward로만 갱신하고 랭킹 작업 브랜치는 기존 sync overlay를 사용한다. 마지막으로 반영한 소스가 같으면 배포를 생략한다. 구현은 `scripts/refresh_team_skills.sh`다.

## Codex 스킬 frontmatter 정규화

### 배경

Codex CLI(0.113.0+)는 SKILL.md의 YAML frontmatter를 엄격하게 파싱한다.
Claude Code에서는 허용되는 느슨한 형식(multi-line description, 비표준 들여쓰기)이
Codex에서는 파싱 에러를 일으킨다.

### 정규화 로직 (`codex_skills.py`)

`normalize_skill_markdown_for_codex()` 함수가 느슨한 frontmatter를 strict YAML로 변환:

1. `---` 구분자 안의 frontmatter에서 `name`, `description` 추출
2. `yaml.safe_dump()`으로 strict YAML 재생성
3. body 내용은 그대로 유지

```python
# 변환 전 (Claude Code 호환)
---
name: my-skill
description: |
  여러 줄의 설명
  Use when: ...
---

# 변환 후 (Codex 호환)
---
name: my-skill
description: "여러 줄의 설명\nUse when: ..."
---
```

### 적용 지점

- **글로벌 sync**: `sync.py`의 `_sync_skills_merged(copy_fn=copy_skill_tree_for_codex)`
- **프로젝트 sync**: `project_sync.py`의 `_sync_codex_skills()` → `copy_skill_tree_for_codex()`
- 두 경로 모두 `safe_copy_skill_tree()` → SKILL.md 순회 → 정규화 순서로 동작
