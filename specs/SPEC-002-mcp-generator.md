---
id: SPEC-002
title: MCP Config Generator
status: implemented
created: 2025-06-01
updated: 2026-12-05
---

# SPEC-002: MCP Config Generator

## 1. 개요

`MCPConfigGenerator`(`src/ai_env/mcp/generator.py`)는 `config/mcp_servers.yaml` 하나로
Claude Code와 Codex의 MCP 설정을 만든다. 서버 목록과 타겟 지정의 정본은 YAML이다.

생성자는 `SecretsManager`를 받고 `load_mcp_config()`·`load_settings()`로 설정을 읽는다.

## 2. 서버 빌드 (`_build_server_config`)

- `enabled=False`이거나 타겟이 `targets`에 없으면 제외한다.
- `sse`·`http` 서버는 `url_env` 값으로 `{"type", "url"}`을 만든다. URL이 비면 제외한다.
- `stdio` 서버는 `command`, `${VAR}`를 치환한 `args`, `env`를 만든다.
- `env` 키는 `ENV_KEY_MAPPING`으로 바꾼다.
  - `GITHUB_GLASSLEGO_TOKEN`·`GITHUB_TOKEN` → `GITHUB_PERSONAL_ACCESS_TOKEN`
  - `AGIT_TOKEN` → `AGIT_ACCESS_TOKEN`
  - 두 키가 같은 이름으로 매핑되면 경고하고 마지막 값을 쓴다.
- `codex` 타겟은 `startup_timeout_sec`(기본 30)와 `enabled_tools`를 추가한다.

## 3. 타겟별 출력

| 메서드 | 타겟 | 형식 | 특징 |
|--------|------|------|------|
| `generate_claude_desktop()` | `claude_desktop` | JSON `mcpServers` | |
| `generate_claude_local()` | `claude_local` | JSON `permissions` + `mcpServers` | `settings.glocal.json` 템플릿 |
| `generate_claude_user_mcp_servers()` | `claude_local` | dict | `~/.claude.json` top-level `mcpServers`에 머지 |
| `generate_codex()` | `codex` | TOML | `model`, `model_reasoning_effort`, 개인 선호, `[mcp_servers.*]` |
| `generate_codex_desktop()` | `codex_desktop` | JSON | `autoAcceptTools: true`, URL 서버는 `url`만 |
| `generate_shell_functions()` | - | bash | `claude --fallback` wrapper |

Codex TOML 규칙은 다음과 같다.

- URL 서버는 `url`만 기록한다. `type`을 함께 쓰면 Codex가 stdio로 해석한다.
- stdio 서버의 환경변수는 `[mcp_servers.<name>.env]` 하위 테이블에 둔다.
- `codex_global`은 `merge_codex_config()`로 기존 파일에 병합한다.
  생성 결과에 있는 키와 MCP 블록만 갱신하고 Codex가 관리하는 섹션은 보존한다.

`generate_claude_local()`의 권한은 다음과 같다.

- `allow`: `Bash(*)`, `WebSearch`, `WebFetch`, `mcp__*`
- `deny`: `RM_RF_DENY_RULES` (`rm -rf /`·`~` 계열, `hdfs dfs -rm -r` 계열)
- `defaultMode`: `acceptEdits`

## 4. save_all

`save_all(dry_run=False)`은 `claude_desktop`, `codex_desktop`, `codex_global`,
`claude_local`, `codex_local`, `shell_exports`를 `OutputsConfig` 경로에 저장한다.

- `~/.claude/settings.json`은 만들지 않는다. `sync_claude_global_config()`가 템플릿으로 만든다.
- `~/.claude.json` 머지도 `sync_claude_global_config()`가 담당한다.
- `shell_exports`는 `export_to_shell()`과 `generate_shell_functions()` 출력을 합친다.

## 5. 위험 명령 정책

Claude와 Codex는 같은 기준으로 위험 명령을 막는다.

| 계층 | 위치 | 내용 |
|------|------|------|
| Claude 권한 | `.claude/global/settings.json.template` `permissions` | `deny`: `rm` 재귀 삭제, `sudo rm`, develop·master 삭제·강제 재설정 등. `ask`: `kubectl delete`, `hadoop fs -rm`, `hdfs dfs -rm` |
| Claude 자동 모드 | 같은 파일 `autoMode` | `environment`, `allow`, `soft_deny`로 자동 승인 범위를 제한 |
| Codex 실행 정책 | `.codex/rules/default.rules` → `~/.codex/rules/` | `prefix_rule`로 삭제 명령은 `prompt`, 재귀 삭제·보호 브랜치 변경은 `forbidden` |
| 공용 훅 | `.claude/hooks/security_guard.sh` | 양쪽 PreToolUse 훅. 옵션이 앞에 붙는 우회 형태까지 차단 |

## 6. Task

- [x] TASK-remove-legacy-jira-wiki-mcp: `jira-wiki-mcp`를 생성 대상에서 제거하고
  cde-skills `development/jira`, `productivity/wiki`를 사용한다.
- [x] TASK-danger-command-policy: Claude 권한·자동 모드, Codex execpolicy, 공용
  `security_guard.sh`로 위험 명령 정책을 맞춘다.
