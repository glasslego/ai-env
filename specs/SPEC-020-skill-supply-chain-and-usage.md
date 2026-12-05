---
id: SPEC-020
title: 스킬 배포 전 검사·버전 고정·사용량 보고
status: draft
created: 2026-12-05
---

# SPEC-020: 스킬 배포 전 검사·버전 고정·사용량 보고

## 문제와 결정

`ai-env sync --skills-all`은 팀 저장소를 pull한 뒤 내용을 검사하지 않고 `~/.claude`, `~/.codex`, `~/.agents` 세 곳에 배포한다.
MCP 서버도 `@latest`로 받아서, 업스트림이 바뀌면 두 에이전트의 동작이 말없이 바뀐다.
토큰 절약을 목표로 hook·지침을 줄여 왔지만 Claude·Codex 사용량을 실측하는 수단이 없다.

2026-12 GitHub 트렌딩에서 같은 문제를 푸는 도구가 늘고 있다(2026-12-05 조사).

- 스킬 정적 검사: skillsaw, skill-lint, SkillVet, secure-skills. 마켓 스킬의 최대 46.8%가 악성으로 분류된다는 보고(arXiv 2603.16572)가 있다.
- 사용량 보고: ccusage(19.7k★, `ccusage codex` 지원), tokenusage.

결정한다.

- 검사·고정·보고만 추가한다. 스킬 묶음·병렬 에이전트 앱·프로필 전환은 기존 기능이나 외부 앱으로 충분하므로 만들지 않는다.
- 사용량은 ccusage를 감싸서 쓴다. 기록 파서를 새로 만들지 않는다.
- 위반을 막을지 경고만 할지는 TASK-01 첫 실측 결과를 보고 정한다. 기본은 경고다.

## Task

- [ ] TASK-01 (must): 스킬·규칙 배포 전 정적 검사.
  - AC: `ai-env skills lint`가 배포 대상 스킬(개인·팀), rules, guides, agents를 검사한다.
    검사 항목은 프롬프트 인젝션 문구, 자격증명·토큰 패턴, 외부 URL로 내용을 보내는 명령,
    깨진 상대 링크, SKILL.md frontmatter 누락, description 길이·토큰 예산 초과다.
    `sync`가 배포 전에 실행하고 위반을 요약해 보여 준다. `doctor`에도 같은 검사를 넣는다.
    결과는 파일·줄·규칙 id로 출력하고 `--json`을 지원한다. 예외는 파일 단위 allowlist로 둔다.
  - Tests: 규칙별 검출·미검출 fixture, allowlist, sync 연동(경고 모드), 비밀값 원문을 출력하지 않음.
- [ ] TASK-02 (should): MCP 패키지·팀 스킬 저장소 버전 고정.
  - AC: `ai-env.lock`에 MCP npm 패키지 버전과 팀 스킬 저장소 커밋 SHA를 기록한다.
    `mcp/generator.py`는 lock의 버전으로 설정을 만든다. `sync --skills-all`은 lock의 SHA로 맞추고,
    `ai-env lock update [--mcp|--skills]`로만 올린다. `doctor`가 lock과 실제 상태의 차이를 보고한다.
  - Tests: lock 읽기·쓰기, `@latest` 치환, SHA 고정 checkout, 차이 보고, lock 없을 때 현재 동작 유지.
- [ ] TASK-03 (should): Claude·Codex 통합 사용량 보고.
  - AC: `ai-env usage [--since YYYY-MM-DD] [--json]`가 ccusage의 Claude·Codex 결과를 합쳐
    일별 토큰·비용과 모델별 내역을 보여 준다. ccusage가 없으면 설치 안내만 출력하고 실패로 끝낸다.
    세션 기록에 사용량을 자동으로 붙이지 않는다.
  - Tests: ccusage JSON 합치기, 미설치 안내, 날짜 필터.

## 후속 후보 (이번 범위 밖)

- 스킬 회귀 평가: 스킬별 기대 동작 케이스를 두고 `claude plugin eval` 또는 SkillCI 방식으로 수동 실행한다.
  TASK-01이 끝난 뒤 비용과 효과를 보고 정한다.
