---
id: SPEC-007
title: Doctor Health Check
status: implemented
created: 2026-02-16
updated: 2026-12-05
---

# SPEC-007: Doctor Health Check

## 1. 개요

`ai-env doctor`는 AI 환경의 건강 상태를 검사하는 진단 명령어다. `.env` 환경변수, Jira·Wiki 인증 배포, 도구 설치 여부, 선호·동기화 상태, 쉘 설정을 한 번에 점검하여 문제를 조기에 발견한다.

### 핵심 설계 결정

- **비파괴적 검사**: 기본 동작은 읽기 전용이며, 파일을 변경하지 않는다.
- **카테고리별 독립 검사**: 각 검사는 독립적으로 실행되며, 하나가 실패해도 나머지는 계속된다.
- **기존 모듈 재활용**: `MCPConfigGenerator`, `SecretsManager`, `preferences.py`, `env_sync.py`의 로직을 재사용하여 "현재 상태 vs 기대 상태"를 비교한다.

## 2. CLI 인터페이스

```bash
ai-env doctor              # 전체 검사
ai-env doctor --json       # JSON 출력 (CI/자동화용)
```

## 3. 검사 카테고리

### 3.1 환경 (Environment)

| 체크 항목 | 검증 방법 | 결과 |
|----------|----------|------|
| `.env` 파일 존재 | `Path.exists()` | pass/fail |
| 필수 환경변수 설정 | `SecretsManager.get()` | provider별 pass/warn |

`check_skill_auth`는 `.env`에 `JIRA_`·`WIKI_` 키가 있을 때만 실행한다. 값은 출력하지 않고 네트워크 인증도 하지 않는다.

| 체크 항목 | 검증 방법 | 결과 |
|----------|----------|------|
| Jira auth | `JIRA_URL`, `JIRA_TOKEN`, Cloud면 `JIRA_EMAIL` 존재 | pass/fail |
| Wiki auth | `WIKI_BASE_URL`·`WIKI_TOKEN`·`WIKI_EMAIL` 존재, Cloud는 Jira 값 fallback 허용 | pass/fail |
| 배포본 일치 | `~/.cde-skills.env`, 팀 저장소 `.env`의 관련 키를 원본과 비교, 권한 600 확인 | pass/warn/fail |

### 3.2 도구 설치 (Tools)

| 체크 항목 | 검증 방법 | 결과 |
|----------|----------|------|
| claude 설치 | `shutil.which()` | pass/warn |
| codex 설치 | `shutil.which()` | pass/warn |

### 3.3 선호 배포 (Preferences)

`check_agent_preferences`는 개인 선호 원본과 Claude `settings.json`·Codex `config.toml`(기본·personal 프로필)을 비교한다. 관리하는 선호 키만 보고 값은 출력하지 않는다.

| 체크 항목 | 결과 |
|----------|------|
| 원본을 읽을 수 없음 | fail |
| 대상 파일 없음 | warn |
| 키 차이 | warn (`ai-env sync --preferences-only` 안내) |
| 일치 | pass |

### 3.4 동기화 드리프트 (Sync Drift)

"지금 `ai-env sync`를 실행했을 때의 결과"와 "현재 파일 내용"을 비교한다.

| 체크 항목 | 검증 방법 | 결과 |
|----------|----------|------|
| `claude_desktop`, `codex_desktop`, `claude_local`, `codex_local` | 생성 결과와 파일 내용 비교 | pass/fail, 파일 없으면 warn |
| `codex_global` | `merge_codex_config()` 적용 결과와 비교 | pass/fail |
| `~/.claude/CLAUDE.md`, `commands/`, `skills/` | 존재 확인 | pass/warn |
| `~/.codex/AGENTS.md`, `~/.codex/skills/` | 존재 확인 | pass/warn |

### 3.5 쉘 설정 (Shell)

| 체크 항목 | 검증 방법 | 결과 |
|----------|----------|------|
| shell_exports.sh 존재 | `Path.exists()` | pass/fail |

## 4. 데이터 모델

```python
@dataclass
class CheckResult:
    name: str           # 검사 항목 이름
    status: str         # "pass", "warn", "fail"
    message: str        # 상태 설명
    category: str       # "env", "tools", "sync", "shell"

@dataclass
class DoctorReport:
    checks: list[CheckResult]
    # passed·warned·failed는 checks에서 계산하는 property다.
```

`run_doctor()`는 `check_env` → `check_skill_auth` → `check_tools` → `check_agent_preferences` → `check_sync_drift` → `check_shell` 순서로 실행한다.

## 5. 파일 구조

| 파일 | 역할 |
|------|------|
| `src/ai_env/core/doctor.py` | 검사 로직 (`run_doctor()` + 개별 체크 함수) |
| `src/ai_env/cli/doctor_cmd.py` | Click 명령어 + Rich 출력 |
| `tests/core/test_doctor.py` | 단위 테스트 |

## 6. 출력 형식

### 기본 (Rich 테이블)

```
🏥 AI Environment Health Check

  Environment
  ✓ .env file exists
  ✓ ANTHROPIC_API_KEY configured
  ⚠ OPENAI_API_KEY not set

  Tools
  ✓ claude installed
  ⚠ codex not found

  Sync Status
  ✓ claude_desktop config up to date
  ✗ codex_global config drifted
  ✓ ~/.codex/AGENTS.md exists

Summary: 8 passed, 2 warnings, 1 failed
```

### JSON (`--json`)

```json
{
  "checks": [...],
  "summary": {"passed": 8, "warned": 2, "failed": 1}
}
```
