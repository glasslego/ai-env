# Claude Code와 Codex 사이의 세션 통신

2026-12-04 확인. GitHub Trending 당일 목록은 참고용으로 확인했고, 기능 판단에는 각 프로젝트의 공개 구현·문서를 사용했다. 아래 기능은 ai-env에 반영한 로컬 전달함을 제외하면 이 Mac의 실제 작업으로 시험하지 않았다.

| 방식 | 후보 | 적합한 상황 |
|---|---|---|
| 로컬 전달함 | [Agent Relay](https://github.com/harinaralasetty/agent-relay), [Hardline](https://github.com/sushiHex/hardline-mcp), [AgentLink](https://github.com/sruthik27/agentlink) | 저장된 메시지 수신, 지연 재개, 여러 저장소에서 이력 확인. 주소 지정과 재시작 후 전달이 중요할 때 유용하다. |
| 실행 중 세션에 전달 | [xsm](https://github.com/ysys143/xsm), [cross-agent MCP](https://github.com/whooperlove/cross-agent_mcp), [agent-intercom](https://github.com/iambashar/agent-intercom) | 실시간 질문·응답이 필요할 때. 실제 앱의 기존 세션을 제어할 수 있는지는 런타임별로 확인해야 한다. 비공개 소켓 의존은 버전 변경 비용이 있다. |
| 통합 작업 관리 | [Paseo](https://paseo.sh/), [Orca](https://github.com/stablyai/orca/blob/main/docs/site/content/docs/cli/orchestration.mdx), [Herdr](https://github.com/herdrdev/herdr) | Paseo는 여러 엔진과 Hub 워크플로, Orca는 Run·작업·메시지·결정 대기, Herdr는 터미널 세션 운용에 강점이 있다. |
| 작업 큐·승인 | [Symphony](https://github.com/openai/symphony/blob/main/SPEC.md), [MAP](https://github.com/gao-xh/multi-agent-protocol) | 이슈 큐에서 무인 작업을 시작하고 검토 상태로 인계한다. Symphony의 상태 전이는 수십 건 운영에 참고할 만하다. MAP은 Git으로 인계·승인 기록을 공유한다. |
| 공식 런타임 제어 | [Codex App Server](https://openai.com/index/unlocking-the-codex-harness/), [Paseo provider adapters](https://github.com/getpaseo/paseo/blob/main/docs/providers.md) | 지원되는 세션·턴 API를 이용해 클라이언트가 관리하는 세션을 제어한다. 엔진별 세션 ID와 실행 상태를 관리한다. |

## ai-env 적용과 다음 검증

현재 브랜치·Task 단위로 메인 1명이 쓰고 상대는 읽기 전용으로 검토한다. 교차 리뷰 결과와 수정은 기존 저널에 연결한다. 이어받을 에이전트는 수신자와 Task로 메시지를 조회하고 필요한 본문 한 건만 읽는다. 이는 긴 대화 복사나 매 턴 두 모델을 호출하는 비용을 줄이는 구조다. 실제 토큰 절감량은 측정하지 않았다.

향후 실시간 전달은 지원되는 클라이언트 API로 작은 읽기 전용 실험부터 한다. 수십 건을 운용할 때는 Task별 재시도 한도, 단일 작성자, 실패 상태와 승인할 정확한 커밋을 먼저 관리한다. 단계적 목표는 인계 누락 0건, 같은 단계 중복 실행 0건, 평상시 최종 승인 1회다. 도구 승인이 정책상 필요한 작업은 별도로 집계한다.
