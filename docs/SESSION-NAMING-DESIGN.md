# Claude·Codex 세션 이름 관리 설계안

Spec/Task: `spec-session-naming/task-design` · 2026-11-15 · 제안, 미구현.

## 추천

화면에서 찾는 이름, 같은 작업을 연결하는 키, 실제 대화를 재개하는 ID를 구분한다.
기존 공용 기록을 활용하고 세션 전체를 다시 요약하는 시스템은 추가하지 않는다.

| 항목 | 용도 | 예시 |
|---|---|---|
| 표시 이름 | 사람이 목록에서 작업을 찾음 | `ai-env · 세션 이름 관리 설계` |
| 작업 키 | Claude·Codex·worktree의 같은 일을 연결 | `spec-session-naming/task-design` |
| 도구별 세션 ID | 정확한 대화 재개·원본 연결 | agent + 프로필 + native session/thread ID |

제목은 식별자가 아니다. 같은 제목을 쓰는 다른 세션과 하나의 작업에 연결된 여러 세션을 허용한다.
Claude 세션 ID와 Codex thread ID를 서로 같은 값으로 취급하지 않는다.

## 현재 구현에서 확인한 점

- `JournalEntry`에는 agent, scope, title, task, jira, session_id, parent가 이미 있다.
- `session record --title`은 개별 작업 보고의 제목이다. 대화 전체의 표시 이름을 저장·동기화하는 옵션이 아니다.
- 제목이 없으면 요청/보고의 첫 줄에서 최대 80자를 선택한다. 질문 문장·긴 완료 보고가 목록 제목이 될 수 있다.
- 기록 파일명의 제목은 40 UTF-8 바이트로 줄여지며 ID로 구분된다. 긴 한글 제목은 파일명에서 짧게 보일 수 있다.
- 수동 기록의 session_id 기본값은 manual이다. 이 값으로는 실제 앱 대화로 돌아갈 수 없다.
- hook의 state는 프로젝트·agent·session_id로 격리되지만 SessionEnd에 지운다. 영구 이름 등록부로 사용하지 않는다.
- 저장소 origin/worktree 기반 공용 기록 경로와 parent 연결은 이미 있으므로 재사용한다.

근거: `src/ai_env/core/session_journal.py`, `session_hooks.py`, `session_storage.py`, `src/ai_env/cli/session_cmd.py`.

## 제목 규칙

기본: `프로젝트 · 구체적인 작업`. Jira가 있으면 `프로젝트 · Jira키 · 짧은 작업`.

| 상황 | 예시 |
|---|---|
| 환경 개선 | `ai-env · Jira·Wiki 인증 복구` |
| 코드 작업 | `kamek-batch · CDETEAM-1855 · 피처 검증` |
| 같은 Task의 병렬 리뷰 | `kamek-batch · CDETEAM-1855 · 피처 검증 · 리뷰` |
| 문서 작업 | `위키 · 랭킹 공통 마트 설계` |
| 경력 준비 | `커리어 · DAE Product 면접` |

- 프로젝트명·Jira·핵심 명사를 앞에 놓고 핵심 동작을 붙인다. 길이 목표는 약 25~45자이며 강제 제한은 아니다.
- 도구 이름·모델명·일시·진행중/완료 상태는 제목에 반복하지 않고 목록의 별도 열·메타데이터에 둔다.
- 프로젝트 화면 안에서는 중복 프로젝트 접두사를 생략할 수 있다. 전체 목록에서는 프로젝트 열로 구분한다.
- 첫 요청에서 목적이 드러났을 때 한 번 정한다. 일반 질문·검증·재시작마다 이름을 바꾸지 않는다.
- 사용자가 붙인 제목은 잠근다. 자동 이름은 주목적이 바뀌었을 때만 갱신 후보를 만든다.
- 새로운 목적의 독립 작업은 새 세션 후보로 제안한다. 사용자 요청 없이 세션을 생성하거나 기존 세션을 닫지 않는다.
- 제목·자동 후보에는 토큰·이메일·고객/상품/계정 식별자와 민감한 원문을 넣지 않는다.

## 도구 연계

2026-11-15 공식 문서 확인. 설치 버전과 각 실행 표면의 지원 여부는 구현 시 확인한다.

- Claude Code: `/rename <name>`과 `claude --resume <name 또는 ID>`를 제공한다. 시작 시 `claude -n <name>`도 가능하다. [공식 세션 문서](https://code.claude.com/docs/en/sessions#name-your-sessions)
- Codex CLI: `/rename <name>`으로 현재 대화의 저장 이름을 바꾸고, `codex resume`은 이름·ID를 지원한다. [공식 CLI 문서](https://learn.chatgpt.com/docs/developer-commands?surface=cli)
- Codex Desktop: 이 환경의 `set_thread_title` 도구로 지정 대화 제목을 바꿀 수 있다. CLI와 Desktop을 별도 연결 대상으로 다루고, 한쪽 변경이 다른 쪽에도 반영됐다고 추정하지 않는다.
- 이름 충돌 시 UUID와 프로젝트·프로필을 확인해 재개한다. 다른 도구의 transcript를 native resume에 그대로 넘기지 않는다. 도구 전환은 같은 Task의 공용 work/review/fix와 인계 요약을 활용한다.
- 내부 SQLite·JSONL·앱 저장소를 직접 고치지 않는다. 공식 명령·제공된 앱 도구가 없는 환경에서는 공용 이름만 저장하고 앱 반영 여부를 미지원으로 구분한다.

## 구현한다면 작은 두 단계로

### 1. 공용 이름·조회

- 기존 기록의 `title`은 개별 보고 제목으로 보존한다. 대화 표시 이름은 별도 선택 필드 `session_name`, 수동 제목 보호용 `name_source` 등으로 구분한다.
- 기존 title·task·native ID를 재사용하고 이름 변경 때문에 불변 기록 파일을 rename하거나 과거 frontmatter를 일괄 수정하지 않는다.
- 현재 세션 ID가 확인된 경우에만 연결한다. 미확인 수동 기록은 unlinked로 남기고 임의의 최근 세션에 붙이지 않는다.
- 목록은 `프로젝트 | 이름 | task | 도구/프로필 | 최근 활동 | 재개 가능 여부`로 간결하게 표시한다. 기존 기록에서 파생 조회하고 필요한 연결 메타데이터만 작게 보관한다.
- 프로필은 company/personal 계정 컨텍스트이고 기존 scope(kakao/personal/unclassified)는 기록 분류다. 두 개를 같은 필드로 합치지 않는다. 원본 접근은 해당 도구·프로필의 권한을 따른다.
- CLI 확장 후보는 `session name`, `session locate`다. 현재 존재하는 명령이 아니며 실제 인터페이스는 구현 Task에서 확정한다.

### 2. 앱 이름 반영

- 제공되는 공식 도구가 있는 현재 대화부터 반영한다. 반영 성공·실패를 공용 이름과 별도로 기록한다.
- 실패 시 원래 앱 제목을 보존한다. 성공하지 않은 변경을 동기화 완료라고 쓰지 않는다.
- fork는 새 native ID와 원본 관계를 보존한다. 같은 Task의 재개인지 독립 실험인지에 따라 작업 연결을 선택한다.
- hook은 새 native ID와 첫 유효 요청의 가벼운 메타데이터만 수집한다. 기존 시스템 주입 프롬프트 필터를 재사용한다.
- 매 turn 외부 LLM을 호출해 제목을 만들거나 전체 transcript를 스캔하지 않는다. 사용자가 준 주제·Jira·기존 Task를 우선한다.

## 확인할 시나리오

- Claude → Codex 전환: 같은 Task 검색에서 두 세션을 찾고 각 native ID로 구분한다.
- 동일 제목·다른 repo/프로필: 자동으로 잘못 재개하지 않는다.
- 수동 제목: 후속 질문·자동 Stop·재개로 덮어쓰지 않는다.
- 오래된 기록: 새 필드가 없어도 기존 list/show/parent/압축·복원과 링크가 동작한다.
- UI 이름 변경 실패·미지원: 기록과 원래 대화를 보존하고 상태를 사실대로 보여준다.

이번 작업은 소스·공식 문서 대조와 설계 문서 작성이다. 이름 변경·기능 구현·실제 재개 검증은 수행하지 않았다.
