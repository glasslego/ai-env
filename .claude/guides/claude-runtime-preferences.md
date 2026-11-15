# Claude Code 런타임 선호 설정

Spec/Task: `spec-claude-preferences/task-focus-cost` · 2026-11-15.
설치 버전 2.1.323에서 공개 설정 문서를 확인했다. 사용자 요청: /config 유형의 옵션 최적화.

## 적용값

선호 정본: `config/agent_preferences.json`의 claude 항목. 회사·개인 템플릿 생성 시 공통 병합한다.
실제 user 설정: `~/.claude/settings.json`, `~/.claude-personal/settings.json`.

| /config 항목 | 설정 키 | 값 | 선택 이유 |
|---|---|---|---|
| Auto-compact | autoCompactEnabled | true | 긴 작업 지속 |
| Idle compaction | idleCompaction | true | 재개 시 긴 문맥 압축 |
| Continue automatically at usage limit | autoContinueAtUsageLimit | true | 사용 한도 회복 후 작업 지속 |
| Switch models when flagged | switchModelsOnFlag | false | 모델 변경은 사용자 선택 |
| Show tips | spinnerTipsEnabled | false | 반복 안내 축소 |
| Claude-drafted feedback | feedbackDrafts | off | 자동 피드백 초안 제외 |
| Reduce motion | prefersReducedMotion | true | 표시 간소화 |
| Thinking mode | alwaysThinkingEnabled | true | 추론 유지 |
| Prompt suggestions | promptSuggestionEnabled | false | 후속 프롬프트 제안 제외 |
| Session recap | awaySummaryEnabled | true | 작업 재개 지원 |
| Rewind code | fileCheckpointingEnabled | true | 편집 복구 지점 유지 |
| Dynamic workflows | enableWorkflows | true | 요청 시 복합 작업 기능 사용 가능 |
| 자동 ultracode | ultracode | false | 매 작업의 자동 workflow 계획 제외 |
| Ultracode keyword trigger | workflowKeywordTriggerEnabled | false | 단어 언급만으로 workflow를 시작하지 않음 |
| Dynamic workflow size | workflowSizeGuideline | small | workflow의 에이전트 규모를 작게 권고 |

## 해석과 경계

- small은 비용·에이전트 수의 강제 상한이 아니다. 실제 workflow 실행 전 요청 범위와 규모를 확인한다.
- UI tips·애니메이션 축소는 가독성 선택이며 모델 토큰 절감률로 계산하지 않는다. 비용·속도는 측정하지 않았다.
- Opus 5.5처럼 thinking을 항상 사용하는 모델은 thinking=false로 꺼지지 않는다. 모델 변경이나 임의의 thinking budget 제한으로 대신하지 않는다.
- autoContinueAtUsageLimit은 claude.ai 사용 한도 리셋 대기다. ai-env의 에이전트/model fallback, API provider의 quota 재시도와 구분한다.
- switchModelsOnFlag=false는 대화형에서 선택을 묻는다. 대화창 없는 -p 실행은 해당 요청이 오류로 끝날 수 있다. 자동 모델 변경으로 우회하지 않는다.
- idle compaction은 세션·prompt cache·provider 등 적용 조건이 있다. true를 저장했다고 모든 세션에서 실행됨을 뜻하지 않는다.
- managed 설정·환경변수·프로젝트 override가 우선할 수 있다. /status와 /config에서 실제 적용 상태를 확인한다. ~/.claude.json의 계정·기능 플래그·기록을 임의로 편집하지 않는다.
- 사용자 화면의 나머지 32개 항목은 이번에 확인하지 않았으며 일괄 변경하지 않았다.

## 배포와 검증

- 이번 적용은 기존 runtime JSON에 위 키 15개만 병합했다. 모델·인증·권한·hook 등 나머지 키가 동일함을 검증했고, 원본은 `~/.ai-env/backups/claude-preferences-<시각>/`에 600 권한으로 보관했다.
- 선호만 재배포할 때는 `ai-env sync --preferences-only`를 사용한다. 공통 배포 절차는 `agent-runtime-preferences.md`를 따른다.
- 이후 전체 글로벌 설정 배포는 템플릿 전체를 사용하는 `ai-env sync --claude-only`의 기존 동작이다. 모델 등 별도 runtime override도 템플릿과 비교한 뒤 실행한다.
- `sync --instructions-only`는 CLAUDE/AGENTS·rules·guides 전용이다. 이 JSON 설정이나 모델은 배포하지 않는다.
- JSON 구조와 기존 동기화 테스트를 확인했다. 실제 /config 화면·네트워크 호출·LLM 비용은 검증하지 않았다.

정본 근거: [Claude 공식 설정 키](https://code.claude.com/docs/en/settings-reference), [파일·우선순위](https://code.claude.com/docs/en/settings).
Context7 조회 실패 후 공식 문서로 확인했다.
