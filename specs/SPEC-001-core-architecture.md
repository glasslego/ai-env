---
id: SPEC-001
title: Core Architecture & Config Management
status: implemented
created: 2025-06-01
updated: 2026-12-05
---

# SPEC-001: Core Architecture & Config Management

## 1. 목적

ai-env는 Claude Code와 Codex의 설정·MCP 서버·지침·스킬을 한 저장소에서 관리한다.
YAML과 `.env`를 읽어 각 도구가 요구하는 형식으로 생성하고 배포한다.
지원 대상은 Claude Code(Desktop 포함)와 Codex(CLI·Desktop) 두 가지뿐이다.

```
config/settings.yaml + config/mcp_servers.yaml   ← 구조 설정 (git 추적)
.env                                              ← 시크릿 (gitignored)
.claude/, .codex/, megan-harness/                 ← 지침·훅·스킬 원본
         ↓  ai-env sync
├─ Claude Desktop  claude_desktop_config.json
├─ Claude Code     ~/.claude/ (CLAUDE.md, settings.json, rules, guides, agents, hooks, skills)
│                  ~/.claude.json top-level mcpServers
├─ Codex Desktop   ~/.codex/codex.config.json
├─ Codex CLI       ~/.codex/config.toml, AGENTS.md, rules, hooks, skills, ~/.agents/skills
└─ Shell           generated/shell_exports.sh (export + claude/codex wrapper 함수)
```

## 2. 모듈 구조

```
src/ai_env/
├── cli/            # Click + Rich 명령. __init__.py가 main 그룹과 setup·secrets·config를 정의
│   ├── sync_cmd.py, env_sync_cmd.py, generate_cmd.py, status_cmd.py, doctor_cmd.py
│   ├── project_cmd.py, review_cmd.py, session_cmd.py, wiki_cmd.py, bedrock_cmd.py
├── core/
│   ├── config.py        # Pydantic 모델 + YAML 로더
│   ├── secrets.py       # SecretsManager (.env 로드, ${VAR} 치환, 마스킹, shell export)
│   ├── sync.py          # Claude·Codex 글로벌 동기화 (SPEC-003)
│   ├── project_sync.py  # 프로젝트 로컬 .claude → .codex 동기화
│   ├── codex_skills.py  # Codex용 SKILL.md frontmatter 정규화
│   ├── preferences.py   # 모델·인증·권한과 분리한 개인 선호 배포
│   ├── env_sync.py, env_example.py   # 팀 저장소 .env 배포, .env.example 생성
│   ├── doctor.py        # 건강 검사 (SPEC-007)
│   ├── review_gate.py, cross_review.py   # push 전 교차 리뷰 게이트
│   ├── session_*.py     # 공용 작업 기록·hook·보관·요약
│   ├── wiki_documents.py  # LLM Wiki 검색·등록 (SPEC-016)
│   ├── bedrock.py, file_io.py
└── mcp/
    ├── generator.py     # MCPConfigGenerator (SPEC-002)
    └── vibe.py          # claude --fallback shell 함수 생성
```

CLI 명령 목록의 정본은 README다.

## 3. 설정 소스

| 소스 | 내용 |
|------|------|
| `config/settings.yaml` | `Settings`: `default_agent`, `codex_model`, `codex_model_reasoning_effort`, `cmux_enabled`, `agent_priority`, `fallback_log_dir`, `providers`, `outputs`, `extra_env_keys` |
| `config/mcp_servers.yaml` | `MCPConfig.mcp_servers`: 서버별 `MCPServerConfig` |
| `.env` | 시크릿 값. `SecretsManager`가 `.env` → `os.environ` 순서로 조회 |

`MCPServerConfig` 필드는 다음과 같다.

- `enabled`, `type`(`stdio` | `sse` | `http`), `command`, `args`, `env_keys`, `url_env`
- `targets`: `claude_desktop`, `claude_local`, `codex`, `codex_desktop` 중 배포 대상
- `startup_timeout_sec`, `enabled_tools`: Codex 전용

## 4. 로딩 규칙

- `load_settings()`·`load_mcp_config()`는 `_load_yaml_model()`을 거친다.
- 파일이 없거나 비어 있으면 기본 모델을 반환한다. 파싱·검증 실패는 `ValueError`다.
- `get_project_root()`는 `core/config.py` 위치에서 네 단계 위를 루트로 쓴다.
- `expand_path()`는 `~`와 `$VAR`를 확장한다.

## 5. 출력 대상

`OutputsConfig` 키와 기본 경로다.

| 키 | 기본 경로 | 생성 메서드 |
|----|-----------|-------------|
| `claude_desktop` | `~/Library/Application Support/Claude/claude_desktop_config.json` | `generate_claude_desktop()` |
| `codex_desktop` | `~/.codex/codex.config.json` | `generate_codex_desktop()` |
| `codex_global` | `~/.codex/config.toml` | `generate_codex()` + `merge_codex_config()` |
| `claude_local` | `./.claude/settings.glocal.json` | `generate_claude_local()` |
| `codex_local` | `./.codex/config.toml` | `generate_codex()` |
| `shell_exports` | `./generated/shell_exports.sh` | `export_to_shell()` + `generate_shell_functions()` |

`OutputsConfig` 밖에서 만드는 출력은 다음과 같다.

- `~/.claude/settings.json`: `.claude/global/settings.json.template`를 치환해 생성한다.
- `~/.claude.json` top-level `mcpServers`: `generate_claude_user_mcp_servers()` 결과를 머지한다.
  Claude Code는 `settings.json`의 `mcpServers`를 읽지 않기 때문이다.

## 6. 설계 원칙

- 단일 소스: 도구별 설정 파일을 직접 고치지 않고 `ai-env sync`로 생성한다.
- 구조와 시크릿 분리: YAML은 git으로 추적하고 값은 `.env`에만 둔다.
- 앱 관리 영역 보존: `codex_global`은 Codex가 관리하는 섹션을 남기고 ai-env 키·MCP 블록만 갱신한다.
- `--dry-run`으로 쓰기 없이 결과 경로를 확인할 수 있다.
