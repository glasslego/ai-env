# 개인 코딩 에이전트 선호 설정 — Claude·Codex

Spec/Task: `spec-agent-preferences/task-02` · 2026-11-15.
지원 대상은 ai-env가 관리하는 Claude Code와 Codex CLI/Desktop의 공용 로컬 설정이다.

## 정본과 배포

- 선호 정본은 `config/agent_preferences.json`이다. 모델·인증·권한·MCP·hook은 이 파일에 넣지 않는다.
- Claude 상세 선택 이유는 `claude-runtime-preferences.md`를 따른다. Claude 템플릿 생성과 Codex config 생성에도 이 정본을 사용한다.
- 모델·인증·권한을 유지하고 선호만 적용할 때:

```bash
uv run ai-env sync --preferences-only --dry-run
uv run ai-env sync --preferences-only
```

- 회사·개인 프로필에 적용한다. 프로필 디렉터리가 없는 대상은 건너뛰고 새로 만들지 않는다. 같은 파일을 가리키는 symlink는 한 번만 기록하고 링크를 보존한다.
- 모든 대상의 JSON/TOML 구문을 확인한 다음 쓰기를 시작한다. 실제 변경 전 `~/.ai-env/backups/agent-preferences/`에 비공개 백업을 만들고 원자적으로 교체한다. 백업은 설정 파일별 최근 10개만 남긴다. 변경이 없는 대상은 백업·쓰기 없이 출력에서도 제외한다.
- 파일별 원자적 교체이며 여러 대상 전체의 transaction은 아니다. 쓰기 중 파일시스템 오류가 나면 일부 대상만 반영됐을 수 있으므로 백업과 대상 파일을 대조한다.
- 공통 지침·가이드 배포는 별도 `sync --instructions-only`. 전체 `sync`는 모델·MCP 등 기존 관리 범위도 배포하므로 선호 전용 명령과 구분한다.
- `ai-env doctor`는 위 프로필의 선호 키 누락·차이·설정 구문을 읽기 전용으로 검사한다. 값은 출력하지 않으며, 모델·인증·추가 설정은 비교 대상에서 제외한다. 파일 일치는 런타임 지원이나 실제 동작 검증을 뜻하지 않는다.

## Codex 적용

설치된 Codex CLI 0.162.1과 공식 설정 문서에서 키를 확인했다.

| 설정 | 값 | 목적 |
|---|---|---|
| model_verbosity | low | 지원 모델에서 짧은 응답 선호 |
| hide_agent_reasoning | true | 내부 reasoning 이벤트 표시 축소, 추론 강도 변경 아님 |
| history.persistence | save-all | 검색·작업 재개 기록 유지 |
| tui.animations | false | 애니메이션 축소 |
| tui.show_tooltips | false | 반복 안내 축소 |
| tui.auto_recap | true | 복귀 시 작업 파악 지원 |
| tui.notifications | true | 작업·승인 알림 유지 |
| tui.notification_condition | unfocused | 터미널을 떠났을 때 알림 |

- 모델·reasoning effort는 현재 사용자의 선택을 보존한다. 압축 임계값·문맥 크기·tool output 제한을 근거 없이 고정하지 않는다.
- UI 옵션과 reasoning 표시 축소를 실제 토큰 절감으로 계산하지 않는다. verbosity 지원·의미는 provider/model에 따라 달라질 수 있다.
- Desktop이 공유 config를 읽더라도 TUI 전용 설정이 Desktop UI에 동일 적용된다고 표현하지 않는다. 모델 출력 선호와 공용 AGENTS/rules는 실행 표면의 설정 계층을 따른다.
- 공통 리뷰·간결한 코드·필요한 테스트·Markdown 위키·경력 근거 활용은 CLAUDE/AGENTS와 필요할 때 읽는 guides로 유지한다.

## 보존 검증

- TOML 병합은 생성 결과가 명시한 키만 변경하고, 원본에만 있는 features/env/tui 내부 상태·plugins·프로젝트 신뢰를 보존한다.
- CLI 미리보기는 파일·디렉터리·백업을 만들지 않는다. 모델 변경 키가 선호 정본에 있으면 배포를 거절한다.
- 다른 독립 personal 설정 파일도 개별 병합한다. 현재 Codex personal은 회사용 config에 대한 symlink이며 인증 파일은 별도 그대로 둔다.
- 이 기능은 기존 대화 이름이나 transcript를 바꾸지 않는다. 세션 이름 관리는 `docs/SESSION-NAMING-DESIGN.md`의 별도 미구현 제안이다.
- 실제 비용·시간 절감률은 미측정이며 실제 LLM 호출을 검증 목적으로 추가하지 않는다.

근거: [Codex 공식 설정](https://learn.chatgpt.com/docs/config-file/config-reference), [Claude 공식 설정](https://code.claude.com/docs/en/settings-reference).
Context7 조회 실패로 공식 문서를 직접 확인했다.
