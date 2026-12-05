# ai-env Spec Registry

현재 기능의 계약만 유지한다. 완료된 정리 작업의 상세 이력은 Git 기록을 확인한다.

| Spec | 기능 |
|---|---|
| [SPEC-001](SPEC-001-core-architecture.md) | Core Architecture & Config Management |
| [SPEC-002](SPEC-002-mcp-generator.md) | MCP Config Generator |
| [SPEC-003](SPEC-003-sync-and-skills.md) | Claude Global Sync & Skills Management |
| [SPEC-005](SPEC-005-agent-fallback.md) | Agent Fallback (claude --fallback) |
| [SPEC-007](SPEC-007-doctor-health-check.md) | Doctor Health Check |
| [SPEC-014](SPEC-014-cross-agent-handoff.md) | Cross-Agent 핸드오프 (cwd 격리) |
| [SPEC-015](SPEC-015-megan-skills-harness.md) | Megan Skills Harness |
| [SPEC-016](SPEC-016-llm-wiki-document-workflow.md) | 문서 작업의 LLM Wiki 검색·등록 연계 |
| [SPEC-017](SPEC-017-shared-session-journal.md) | Claude·Codex 공용 작업·리뷰 기록과 압축 보관 |
| [SPEC-019](SPEC-019-cross-agent-review.md) | push 전 셀프·교차 에이전트 리뷰 |
| [SPEC-020](SPEC-020-skill-supply-chain-and-usage.md) | 스킬 배포 전 검사·버전 고정·사용량 보고 (draft) |

새 작업은 Spec/Task 경계를 기록하고, [공용 템플릿](../megan-harness/skills/ai-env/spec-manager/references/spec-template.md)을 사용한다.
