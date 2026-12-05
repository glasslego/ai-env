# Specs Changelog

SPEC 문서 관련 변경 이력은 이 파일에서만 관리합니다.

## v1.7 (2026-12-05)

- 오래된 spec 삭제: `SPEC-004`(CLI 정본은 README), `SPEC-006`(Teammate Mode·permissions 제거, 스킬 frontmatter 정규화는 `SPEC-003`으로 이관),
  `SPEC-013`(끝난 범위 축소 작업), `SPEC-018`(모든 Task 완료, 결과는 hook·guides에 반영)
- 일회성·미구현 docs 7개 삭제(SESSION-NAMING-DESIGN, AI-ENV-REVIEW, RANKING-PLUGIN-ASSESSMENT, harness-analysis, harness-research, skills-token-analysis, team-skills-env-audit)
- `SPEC-020` 초안 추가: 스킬 배포 전 검사·버전 고정·사용량 보고

## v1.6 (2026-07-23)

- ai-env 사용 범위를 **Claude Code + Codex 설정 동기화** 전용으로 축소
- 기능 제거 (코드 + 테스트 + 문서 일괄 삭제)
  - Deep Research API 디스패치 (`SPEC-008`)
  - 6-Phase 통합 워크플로우 파이프라인 및 `/workflow` (`SPEC-009`)
  - 리서치 파이프라인
  - Obsidian 세션 저장 (`ai-env session save`, SPEC-013의 일부)
- 제거된 CLI 그룹: `ai-env pipeline`, `ai-env session`
- 제거된 설정/에셋: `config/topics`, `config/templates`, `session-save`/`research` 스킬
- SPEC 문서 삭제: `SPEC-008`, `SPEC-009`

## v1.5 (2026-04-30)

- `SPEC-014-cross-agent-handoff.md` 추가 (status: implemented)
  - Claude SessionEnd 시 cwd 메타가 포함된 핸드오프 파일을 항상 작성
  - 글로벌 인덱스 `~/.claude/handoffs/index.jsonl` 에 한 줄 JSON append
    (다른 머신/터미널에서 "최근 어디서 끊겼나" 빠른 조회용)
  - `.claude/skills/handoff-resume/SKILL.md` 추가 — Codex CLI 등 SessionStart
    hook 이 없는 환경에서 사용자 트리거("이어서 해줘") 로 같은 cwd 핸드오프 인계
  - 글로벌 CLAUDE.md 에 cross-agent 핸드오프 정책 추가 (cwd 격리 강제)
- 변경: `.claude/hooks/session_end.sh` 에 cwd 헤더 보충 + 글로벌 인덱스 append
- 변경: `.claude/global/CLAUDE.md` 에 핸드오프 정책 섹션 추가

## v1.4 (2026-04-30)

- `SPEC-013-claude-codex-focused-and-session-save.md` 추가 (status: implemented)
  - Claude Code + Codex 중심으로 사용 범위 정리
  - Codex의 Claude 자산 활용 강화: `~/.codex/commands/`, `~/.codex/project-profile.yaml` 미러
  - `ai-env session save` CLI + `.claude/skills/session-save/SKILL.md` 신규 추가
    (Obsidian vault에 세션 컨텍스트 저장)
- 후속 정리(B-1~B-7): Gemini/Antigravity/ChatGPT Desktop 지원 코드 완전 제거
  - `MCPConfigGenerator`에서 `generate_gemini`/`generate_antigravity`/`generate_chatgpt_desktop`/`_OUTPUT_PROVIDER_MAP` 삭제
  - `core/sync.py`의 `sync_gemini_global_config()` 삭제
  - `OutputsConfig`에서 `gemini_*` / `antigravity` / `chatgpt_desktop` 필드 제거
  - `config/mcp_servers.yaml`의 모든 `targets:`에서 동일 항목 제거 (47건)
  - `cli/generate_cmd.py`에서 `gemini` / `antigravity` / `chatgpt-desktop` 서브커맨드 삭제
  - `core/doctor.py`의 도구 검사 대상을 `claude` + `codex`로 축소
  - 관련 테스트 정리/축소
- 신규 모듈: `core/session_save.py`, `cli/session_cmd.py`
- Deep Research API 디스패치(`core/research.py`)는 외부 API 호출 전용 기능으로 잔존 (sync와 무관).
- 테스트: 309 → 303 (Gemini 전용 테스트 제거), 모두 통과

## v1.0 (2026-02-14)

- 초기 SPEC 문서 6개 작성 (구현 기반 역방향 설계 문서)
  - `SPEC-001-core-architecture.md`
  - `SPEC-002-mcp-generator.md`
  - `SPEC-003-sync-and-skills.md`
  - `SPEC-004-cli-interface.md`
  - `SPEC-005-agent-fallback.md`
  - `SPEC-006-codex-integration.md`
- 프로젝트 기능 반영 정비
  - MCP 서버 추가: `fetch`, `filesystem`, `git`, `memory`, `supabase`, `browserbase`
  - `vibe` rate-limit 감지 및 자동 복귀 문서 반영
  - 불필요 스킬 삭제 (5개, 1765줄)

## Timeline

- 2025-12-22: 초기 구축 (SPEC-001, 002, 004)
- 2026-01-06: Sync 모듈 (SPEC-003)
- 2026-01-27: MCP 확장 (GitHub Kakao, glocal 도입, ChatGPT Desktop 타겟)
- 2026-01-28: MCP 대량 추가 (Context7, Brave Search, Mem0, BrowserAct)
- 2026-02-04: Skills 동기화 확장 (cde-*skills, 레이아웃 자동 감지)
- 2026-02-09: ChatGPT Desktop 독립 타겟
- 2026-02-13: Codex 통합 + Agent Fallback (SPEC-005, 006)
- 2026-02-14: 정비 및 SPEC 문서 v1.0 작성
- 2026-02-16: Codex Desktop 타겟, doctor 명령어, fallback 개선 (SPEC-007)
- 2026-02-18: Deep Research API Dispatch, 프롬프트 MD 전환 (SPEC-008)

## v1.3 (2026-02-18)

- Deep Research API Dispatch 구현 (`SPEC-008`)
  - Gemini Deep Research API (`deep-research-pro-preview-12-2025`) 자동 호출
  - OpenAI Deep Research API (`o4-mini-deep-research`) 자동 호출
  - `ai-env pipeline dispatch {topic_id}` CLI 커맨드 추가
  - API 키 없으면 프롬프트 파일 생성으로 graceful fallback
  - httpx AsyncClient 기반, asyncio.gather 병렬 호출
- 심층리서치 프롬프트 Markdown frontmatter 방식 전환
  - `config/prompts/{topic_id}/*.md` 디렉토리 구조
  - YAML frontmatter (track, output, focus) + 본문 (프롬프트)
  - `load_deep_research_prompts()` MD 로더 구현
- Model-level fallback (`--fallback`) 개선
  - Opus → Sonnet → Codex 모델 단위 전환
  - 핸드오프 시 컨텍스트 전달 (Claude → Codex)
- 3-Track 리서치 파이프라인 + Agent-Teams 병렬 처리
- 6-Phase 워크플로우 자동화 (Obsidian 템플릿 + scaffold CLI)
- config/ 정리: 중복 SPEC 파일, 미사용 README 삭제

## v1.2 (2026-02-16)

- Codex Desktop 동기화 타겟 추가 (`~/.codex/codex.config.json`)
  - `generate_codex_desktop()` 메서드 추가 (JSON 형식, SSE url 지원)
  - 공통 MCP 세트 + Docker/SSE 서버에 `codex_desktop` 타겟 등록
  - `ai-env generate codex-desktop` 서브커맨드 추가
- `ai-env doctor` 건강 검사 명령어 구현 (`SPEC-007`)
  - 4개 카테고리: 환경변수, 도구 설치, 동기화 드리프트, 쉘 설정
  - `--json` 옵션으로 CI/자동화 출력 지원
- `claude --fallback` 개선
  - Rate-limit 감지: 종료 코드와 무관하게 로그에서 키워드 검색
  - `--auto` 옵션: 에이전트별 자동 승인 플래그 주입
  - `--to` 옵션: fallback 대상 런타임 지정
- README.md 전면 개선
- Codex 기본 모델 기본값 반영
  - `config/settings.yaml`에 `codex_model`/`codex_model_reasoning_effort` 추가
  - `generate_codex()`에서 `model`/`model_reasoning_effort`를 TOML 생성에 반영

## v1.1 (2026-02-14)

- 권한 정책 완화 (개인 자동화 작업용)
  - Codex deny 규칙을 `rm -rf` 계열 4개로 단순화
  - Claude glocal/global permissions를 `Bash(*)`, `mcp__*`, `WebSearch`, `WebFetch` 중심으로 조정
  - `SPEC-002`, `SPEC-006` 문서 동기화
