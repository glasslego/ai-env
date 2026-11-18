# DBox 스킬 연결

Spec/Task: `spec-dbox/task-01` · 2026-11-18.

- 근거: [DBox 공식 오픈 댓글](https://kakao.agit.in/g/4/wall/382135267#comment_panel_469773735), [공식 저장소](https://github.daumkakao.com/DBP-Public/dbox-skills), [툴 레퍼런스](https://wiki.daumkakao.com/spaces/dbdbp/pages/2208194268/MCP+Tools).
- 확인한 플러그인: 1.2.0, 저장소 HEAD `12bd26d9042c2ecff437cced71c3d43e2a98b71c`.

## Claude Code

```bash
claude plugin marketplace add https://github.daumkakao.com/DBP-Public/dbox-skills.git
claude plugin install dbox@dbox-skills --scope user
```

- 회사/개인 프로필은 각 config 디렉터리에서 공식 플러그인을 설치한다. ai-env 템플릿에 marketplace와 enabledPlugins를 보존한다.
- 다음 세션에서 `/dbox:dbox DB 목록 보여줘`, `/dbox:dbox prod DB 목록 보여줘`로 조회한다. 기본값은 dev다.
- 공식 확인 훅을 유지한다. confirmation을 AI가 대신 작성해 실행하거나 bypass 모드로 우회하지 않는다.
- 업데이트는 두 명령을 따로 실행한다: `claude plugin marketplace update dbox-skills`, `claude plugin update dbox@dbox-skills`. 공식 댓글의 붙어 있는 업데이트 명령을 그대로 한 줄로 실행하지 않는다.

## Codex

- 공용 `dbox-access` 진입점과 `mcp_servers.dbox`를 사용한다. npx 실행 명령은 공식 `.mcp.json`과 동일하다.
- `config/mcp_servers.yaml`의 Codex 전용 조회 allowlist가 생성 결과에 유지된다. `get_*`/`search_*`를 패턴 전체 허용하는 대신 공식 조회 도구 이름만 열어 둔다. 새 도구는 검토 후 추가한다.
- Claude PreToolUse 훅을 이식한 것으로 보지 않는다. Codex 변경 도구는 노출하지 않고 공식 Claude 플러그인으로 안내한다. [Codex MCP allowlist](https://learn.chatgpt.com/docs/extend/mcp).

## 인증·검증 경계

- 공식 안내상 처음 사용하면 SSO 창이 뜨고 하루 첫 로그인으로 최대 10시간 사용한다. 사용자 로그인 완료 전 실제 DB 조회 성공으로 보고하지 않는다.
- 별도 정적 토큰 변수를 ai-env `.env`에 만들지 않는다. 기존 모델·권한·인증·다른 MCP 설정을 보존한다.
- 설치 검증은 plugin 목록·파일·Codex 설정 로딩·allowlist로 확인한다. 실제 조회는 SSO 뒤 읽기 전용 목록부터 확인하고, 설치 검증 중 DB 변경 도구는 실행하지 않는다.
