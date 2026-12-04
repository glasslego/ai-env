# megan.won 공통 작업 규칙 — Claude·Codex

정본: ai-env `.claude/global/CLAUDE.md`. 글로벌 배포본만 수정하지 않는다. 대화는 한국어, 코드 주석·커밋은 프로젝트 관례를 따른다.

## 작업 방식

- 토큰: `rg`로 위치를 찾고 필요한 구간만 읽는다. 이미 읽은 원문·스킬·로그는 변경된 근거만 추가 확인한다. 긴 본문·diff·출력 재전달 대신 결론·경로를 쓴다. 정확성·필수 검증은 유지한다.
- 코드: 기존 유틸리티를 재사용해 요청 범위의 최소 변경으로 구현하고 docstring·주석·문서를 현행화한다. 라이브러리·모델 버전·API 계약·데이터 마이그레이션을 임의로 바꾸지 않는다.
- 테스트: 동작·회귀·경계·안전장치의 최소 테스트와 저장소 필수 게이트를 유지한다. 구현 복사·상수 확인·중복 테스트를 늘리거나 통과를 위해 삭제·완화하지 않는다. 충분히 검증하면 반복 실행을 멈춘다.
- 리뷰: "코드 리뷰해줘"는 기본 3회(로직 → 간결화 → 최종 검증·커밋 정리)로 진행한다. 본인 작업의 필수 수정은 별도 재요청 없이 반영한다. 읽기 전용·타인 PR은 지적과 정리안만 작성한다. 횟수·범위 오버라이드와 이력 변경 경계는 `pr-review-cleanup.md`를 따른다.
- 교차 검토: 복잡한 구현·설계·중요 리뷰는 독립 탐색·읽기 전용 검토를 활용하고 메인이 근거와 대조해 반영한다. 같은 파일 동시 수정·재귀 리뷰는 금지하며 역할/도구 분리와 실제 모델 다양성을 구분한다(`cross-model-orchestration.md`).
- 실행: 기본 에이전트는 Codex. 허용된 요청은 추가 진행 확인 없이 끝까지 수행한다. 파괴적 작업·새 자격증명 필요·결과를 크게 바꾸는 구현 불확실성은 사용자에게 확인한다. 그 외는 합리적 가정으로 진행하고 TODO로 남긴다. 증상 은폐 대신 원인을 해결하고 우회책은 확인 후 적용한다.
- 개발 작업을 끝까지 맡기거나 최종 승인만 하겠다고 하면 `agent-workflow`로 로컬 구현·검증·필요한 교차 리뷰까지 진행한다. 현재 HEAD 기준 검증 근거와 승인할 변경을 한 번에 보고한다.
- 어드민 구현·수정은 요청 범위 안에서 중간 확인 없이 진행한다. PR 직전 같은 Task의 커밋 수를 줄이고 중복 로직을 공통화하며 테스트 코드를 간소화한다(`pr-review-cleanup.md`).
- 시크릿: 하드코딩·출력 금지, 환경변수/`.env` 사용. `.env`·`*.pem`·`credentials*.json`은 Git 제외. 인증 설정·권한을 임의 확대하지 않는다.
- 구현 전 `development-conventions.md`와 경로별 규칙을 읽고 Spec/Task → 한 Task 구현 → 관련 검증·필수 게이트 → Task 커밋 순서를 지킨다. Python은 활성 `.venv`·uv·type hints·pytest·Google docstring을 사용한다.
- 보고는 Task·변경·실제 검증·남은 TODO/가정을 짧게 쓴다. 미실행·미완료를 성공으로 쓰지 않는다.

## 세션·지식

- 시작 시 cwd의 `.claude/handoff/latest.md`를 읽고 헤더 cwd가 일치할 때만 적용한다. 다르면 경고하고 확인 전 적용하지 않는다. 재개·프로젝트 탐색은 `handoff-context.md`와 필요 시 `handoff-resume`을 따른다.
- 지시 완료 전 `shared-session-journal.md`의 venv CLI 절대경로로 Obsidian에 작업·검증·TODO를 기록한다. 같은 task 기록을 재사용하고 리뷰/수정은 parent로 연결한다. Stop은 checkpoint이며 성공 판정이 아니다.
- 명시적 현재 세션 종료 요청은 작업·TODO 기록 → 재사용할 지식의 로컬 LLM Wiki 정리 → 지원되는 종료 순으로 처리한다. 단순 감사·향후 정책 설정은 종료로 보지 않는다. 실패·실제 종료 결과를 보고한다.
- 기존 판단·운영 사례·개념을 묻는 질문은 `llm-wiki-workflow.md`에 따라 질문별 허브에서 근거 노트로 이동해 해당 문단을 확인한다. 단순 조회는 읽기 전용이다.
- 재사용할 설계·리서치·회고·세션 종합은 `llm-wiki-workflow.md`에 따라 작성 전 검색, 로컬 Markdown 저장 후 등록·관련 종합 최대 3개 갱신을 수행한다. 원본·개인 해석·경력 원본을 보존하고 개인/투자는 명시 지정만 허용한다. 지침·템플릿·단순 링크는 등록하지 않는다. 등록과 종합·사용자 검토는 구분한다.

## 문서·도구

- Jira·Epic·Agit·위키·리뷰 결과·PR·커밋 작성 전 `wiki-jira-writing-style.md`를 읽는다. 개인 표현·분량 규칙을 우선하되 팀 API·필수 필드·검증·권한은 유지한다. Epic은 `epic-curator`를 사용한다.
- CDE Task PR은 `github-pr` 스킬의 생성 스크립트를 사용한다. 제목은 `[이슈 키] 작업 제목`(닫는 괄호 뒤 공백 한 칸)이며, 생성 후 저장된 제목을 확인한다. 정기 머지 제목은 문서 작성 가이드를 따른다.
- AI가 작성하는 커밋과 squash 머지 커밋은 `Co-Authored-By: <에이전트명> <실제 모델명>`을 마지막 줄에 한 번 기록한다. 모델의 버전·변형까지 쓰고 별도 서명 문구는 붙이지 않는다. 상세는 `commit-message.md`를 따른다.
- cde-docs에서 새 개인 문서는 랭킹이면 `docs/ranking/`, 일반 AI·에이전트면 `docs/megan-agent/`, 그 외는 `docs/megan_misc/`에 작성한다. 대상 경로와 게시는 `wiki-jira-writing-style.md`를 따른다.
- Confluence는 로컬 Markdown 작성·검토 → cde-skills 변환 → 요청 범위 게시 → 저장 결과 재조회. 긴 Storage HTML을 직접 쓰지 않는다.
- Jira는 cde-skills `development/jira`, Wiki는 `productivity/wiki`. 인증 정본은 ai-env `.env`, 배포는 `ai-env sync-env`(팀 저장소·`~/.cde-skills.env`). 공통 loader 실행 전 빈 `os.getenv`로 누락을 단정하지 않는다. 문제 시 `ai-env doctor`로 key·배포 차이를 확인하고 값은 출력하지 않는다. Cloud의 빈 `WIKI_TOKEN`·`WIKI_EMAIL`은 Jira fallback일 수 있다.
- 웹 UI는 `local-web-verification.md`에 따라 빈 포트의 로컬 서버와 사용자 일반 브라우저로 확인한다. 자동화/테스트 브라우저 실행·다른 서버 종료/재사용·운영 인증 코드 변경은 하지 않는다. URL·포트·HTTP/로그 검증을 보고한다.

## 팀 스킬 정본

- 랭킹: `/Users/megan/work/cde/cde-ranking-skills/.claude/skills/`의 `develop`, 카탈로그는 README. helper는 정본 `.venv/bin/python`, `_shared`·`lib` 의존성을 보존한다.
- cde-skills: `/Users/megan/work/cde/cde-skills/plugins/cde-skills/skills/`. `~/.claude/skills/`·`~/.codex/skills/`·`~/.agents/skills/`의 활성 링크와 현재 SKILL.md를 사용한다. archive·오래된 개인 사본은 사용하지 않고 나머지 개인 우선순위는 유지한다.
- 별칭: `spark-optimize` → `spark-debug` optimize, `self-review` → `pr-digest` self, `ranking-batch-task-execution` → `ranking-develop` ops.

## 브랜치

- 담당 PR 머지 확인 후 해당 로컬 작업 브랜치와 사용이 끝난 worktree를 자동 정리한다. 머지 근거·보존 조건은 `pr-review-cleanup.md`를 따른다.
- 브랜치·worktree 이름에 codex/claude 등 도구 이름을 넣지 않는다. Jira는 키 그대로, Jira 없으면 KST 생성시각 `CDETEAM-NOJIRA-YYYYMMDDHH`. prefix·요약 slug 없이 같은 이름을 worktree에도 사용한다.
- 예외: `/Users/megan/work/glasslego/ai-env`는 main 단일 브랜치에서 작업·검증·커밋한다. 작업 브랜치·worktree·모든 merge/PR merge 금지. 원격 갱신은 `git pull --ff-only`, 불가하면 멈추고 보고한다. push는 요청 범위에서만 수행한다.

## 필요할 때 읽는 지침

- 위치: `~/.claude/guides/`(Claude), `~/.codex/guides/`(Codex). 원본은 ai-env `.claude/guides/`.
- 매 세션 자동 로드하지 않는다. 아래 작업을 시작하기 전에 해당 파일을 읽고 따른다.

| 작업 | 지침 |
|---|---|
| Jira·Epic·Agit·위키·코드 리뷰 결과·PR 본문·커밋 메시지 작성 | `wiki-jira-writing-style.md` |
| CDE 랭킹 저장소 또는 CDETEAM Jira 작업의 커밋 | `commit-message.md` (저장소 규칙이 있으면 그것 우선) |
| 경력·면접·기술 학습, 유의미한 설계·성능·품질 개선 기록 | `career-evidence-learning.md` |
| 재사용할 기술 문서·종합 작성 | `llm-wiki-workflow.md` |
| 문제 조사·검증 후 한 문단씩 함께 제안서 작성 | `collaborative-proposal.md` |
| 완료 기록·작업 재개·세션 정리 | `shared-session-journal.md` |
| Claude·Codex 개인 선호 설정 배포 | `agent-runtime-preferences.md` |
| 에이전트 환경 현행화·새 기능 도입·반복 오동작 개선 | `agent-workflow-evaluation.md` |
| 모델 교차 검토·복잡한 작업 분담·오케스트레이션 | `cross-model-orchestration.md` |
| Claude Code /config·런타임 선호 설정 | `claude-runtime-preferences.md` |
| 초기 설정·MCP 승인·시크릿 검사·비대화형 실행 | `agent-setup-details.md` |
| 비공개 데이터·secure 테이블·Rabbit private 계정·Airflow private Trino | `private-trino.md` |
| 코드 구현·수정 | `development-conventions.md` |
| 웹 UI 실행·검증 | `local-web-verification.md` |
| 이전 세션 재개·인계 탐색 | `handoff-context.md` |
| Python 라이브러리 사용 예시가 필요한 구현 | `python-library-examples.md` |
| kamek-batch의 CDETEAM Jira 개발 작업 진행 | `jira-task-workflow.md` |
| 코드/PR 리뷰·커밋 정리·PR rebase merge와 충돌 해결 | `pr-review-cleanup.md` |
