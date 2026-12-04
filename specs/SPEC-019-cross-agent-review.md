---
id: SPEC-019
title: ai-env push 전 셀프·교차 에이전트 리뷰
status: done
created: 2026-10-31
---

# SPEC-019: ai-env push 전 셀프·교차 에이전트 리뷰

## 문제와 결정

ai-env 코드를 Claude나 Codex가 고친 뒤 리뷰 없이 push된다. 사용자 요청(2026-10-31):
push 전에 작성 에이전트가 셀프 리뷰하고, 다른 에이전트(Claude→Codex, Codex→Claude)에게 리뷰를 받는다.
리뷰 결과는 공용 세션 기록(SPEC-017)에 남기고, 작성 에이전트가 그 기록을 읽어 지적을 검토·반영한다.

- 리뷰·반영은 기존 `session record`의 `review`/`fix` 기록과 `parent` 연결을 그대로 쓴다. 새 저장 형식을 만들지 않는다.
- 셀프 리뷰는 작성 에이전트의 `review` 기록, 교차 리뷰는 상대 에이전트의 `review` 기록이다.
  따라서 push 범위에 Claude·Codex 리뷰가 모두 있어야 한다.
- 리뷰어는 읽기 전용으로 실행한다. 파일 수정·커밋·push·세션 기록을 하지 않고 결과 텍스트만 돌려준다.
- 게이트는 ai-env 저장소의 pre-push hook에서만 동작한다. 다른 저장소 정책은 바꾸지 않는다.

## Task

- [x] TASK-01: 상대 에이전트 리뷰 요청 CLI.
  - AC: `ai-env review request --author claude|codex`가 push 범위(`origin/main..HEAD`)의 커밋·diff와
    같은 task의 이전 review/fix 기록 발췌를 담아 상대 에이전트를 읽기 전용으로 실행한다.
    결과를 상대 에이전트 이름의 `review` 기록으로 저장하고 마지막 `VERDICT:` 줄로 approved/changes-requested를 정한다.
    커밋하지 않은 변경이 있으면 리뷰 대상과 push 대상이 달라지므로 거부한다.
    리뷰어 실행이 실패하면 `blocked` 기록을 남기고 실패를 반환한다. 리뷰어 실행 중 세션 hook은 기록하지 않는다.
  - Tests: 리뷰어 명령(읽기 전용 옵션), 판정 파싱, 기록 메타데이터·parent, 이전 기록 발췌, 미커밋 거부, 실패 기록.
- [x] TASK-02: push 전 리뷰 게이트.
  - AC: `ai-env review check`가 push 범위 커밋에 대해 다음을 모두 만족할 때만 통과한다.
    Claude·Codex의 approved/changes-requested `review`가 각각 1개 이상,
    changes-requested `review`마다 그 기록을 parent로 둔 `fix`가 있음, push할 HEAD에 `review` 또는 `fix` 기록이 있음.
    push할 커밋이 없으면 통과한다. pre-commit pre-push hook으로 실행한다.
  - Tests: 통과·각 실패 사유, 빈 범위, pre-commit 기준 ref 처리.
- [x] TASK-03: 프로젝트 규칙에 절차를 적는다.
  - AC: ai-env `CLAUDE.md`·`AGENTS.md`에 셀프 리뷰→교차 리뷰→리뷰 검토·반영(fix 기록)→게이트 순서를 적는다.
    리뷰 지적은 코드와 대조해 수용·반려를 판단하고 근거를 fix 기록에 남긴다.
  - Tests: 문서 계약(두 파일에 절차·명령 존재), doc-sync.

- [x] TASK-04: 코드 리뷰 요청의 공통 리뷰 루프.
  - AC: 기본 3회 검토, 본인 작업에서 근거가 확인된 필수 수정의 즉시 반영, 읽기 전용 범위 유지.
  - AC: 현재 요청과 저장소 규칙에서 횟수·범위·이력 정리를 오버라이드할 수 있으며 필수 게이트는 유지한다.
  - 검증: 지침·리뷰 스킬·오케스트레이션 스킬 연결과 글로벌 배포본 대조.

## 제외

- 다른 저장소의 push 게이트, push 훅에서 리뷰 회차 강제, 모델·라이브러리 버전 변경.

## TASK-review-cleanup

교차 리뷰는 마지막 비어 있지 않은 줄에 승인 판정이 있을 때만 승인하고, 결과 기록을 실제 검토한 HEAD에 연결한다. 팀 스킬 동기화는 기존 worktree의 로컬 상태를 보존하며, 보관과 동기화의 중복 작업을 줄인다.

## TASK-admin-pr-defaults

어드민 구현·수정은 요청 범위 안의 판단을 맡아 진행한다. PR 직전 같은 Task의 커밋을 최소화하고, 검증된 중복 로직을 공통화하며, 테스트의 중복 설정·검증을 통합한다. 저장소별 필수 검증과 이력 정책을 적용한다.
