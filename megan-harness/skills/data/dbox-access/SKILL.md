---
name: dbox-access
description: DBox DB 그룹·테이블·스키마·접근권한 조회. "dbox", "디박스", "DBox DB 목록", "DBox 테이블 DDL" 요청에 사용한다.
---

# DBox 연결

- 기본 phase는 `dev`. `prod`는 사용자가 명시했을 때만 사용하고 결과에 환경을 표시한다.
- Claude는 공식 `/dbox:dbox` 플러그인을 사용한다. 공식 스킬은 `~/.claude/plugins/marketplaces/dbox-skills/plugins/dbox/skills/dbox/SKILL.md`에서 해당 작업 구간만 읽는다. 개인 프로필에서는 같은 경로의 `.claude-personal` 원본을 사용할 수 있다.
- Codex는 `mcp__dbox__get_*`, `mcp__dbox__search_*` 중 노출된 도구만 사용한다. ai-env의 `enabled_tools`는 공식 스킬 조회 allowlist에서 가져온 목록이다. 테이블/DDL 확인은 조회 결과를 근거로 하고 실행은 하지 않는다.
- Codex에서는 생성·수정·삭제·승인·권한 부여를 실행하지 않는다. 공식 Claude 확인 훅이 적용되지 않으므로 해당 작업은 Claude `/dbox:dbox`로 안내한다. 다른 CLI·직접 API로 우회하지 않는다.
- Claude의 변경 작업도 공식 confirmation 절차와 사람의 직접 확인을 유지한다. 스킬 설치 요청은 DB 변경 승인이 아니다.
- 인증은 공식 `@kakao/dbox-mcp-proxy`의 SSO를 사용한다. 로그인 창이 필요하면 사용자에게 안내하며 토큰을 `.env`에 복사하거나 값·로그인 URL을 출력하지 않는다.
- 연결/설치/업데이트 상세: ai-env `.claude/guides/dbox-integration.md`. MCP가 현재 세션에 없으면 새 세션에서 시작하도록 안내한다.
