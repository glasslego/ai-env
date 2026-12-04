---
name: epic-curator
description: megan.won의 Jira 에픽 작성·수정·라벨링 기본 진입점. 본문은 짧게 쓰고 표준 라벨을 확인·반영한다. 에픽 생성, 에픽 본문 정리, plans 라벨 요청에 사용한다.
---

# Epic Curator — megan custom

본문의 표현·분량은 이 스킬을 우선한다. Jira 쓰기와 검증에는 팀 cde-skills의 활성 `development/epic-curator`와 `development/jira`를 사용한다. 해당 저장소의 `.venv/bin/python`으로 선택한 팀 CLI만 실행한다.

1. **읽기** — 대상 Epic의 실제 필드·라벨·본문과 필요한 근거를 확인한다. 신규 Epic은 유사 이슈, 부모와 Due date를 확인한다.
2. **라벨 필수** — 일반 Epic의 class·category는 각각 하나. 분기는 일정, 순위는 선정 근거, service·`ta-*`는 과제 근거와 팀 기준으로 확인한다. 설정에 등록된 Epic은 `epic_labels.py plan --epic KEY`를 쓰고, 미등록이면 팀 `references/labels.md`와 현재 이슈로 추가·제거안을 만든다. 이미 적합한 라벨과 무관한 기존 라벨은 유지한다. 새 순위나 `ta-*`는 팀 승인 규칙을 따른다. 필요한 근거·승인이 없으면 해당 라벨을 미확정으로 표시한다.
3. **본문** — `☑️` 배경 / 목적 / 기대효과 / 성공 기준 / 완료보고 / 관련 링크를 순서대로 유지한다. 섹션마다 핵심 1개를 기본으로 하고, 필수 rubric과 검증 근거가 더 필요할 때만 늘린다. `- [label] field: value` 형식을 지키고 상세 구현은 링크로 연결한다. 공유 전이면 `* 아지트: 없음 (사유)`로 쓴다. 기존 근거와 사람 작성 내용을 보존한다.
4. **검증·반영** — 초안에는 본문과 라벨 최종안을 같이 보여준다. Jira 쓰기가 승인된 경우 기존 Epic은 `epic_labels.py apply` dry-run을 검토한 뒤 필요한 변경만 `--apply`로 적용한다. 새 Epic은 승인된 라벨을 Jira `create --type Epic`의 `--labels`에 포함한다. 본문을 쓰기 전 `epic_standard.py apply --epic KEY --body-file FILE` dry-run의 fatal 판정을 읽는다. 라벨이 달라지는 초안은 최종 라벨에 해당하는 rubric까지 먼저 대조한다. fatal이 없으면 팀 Jira CLI의 `update --description`으로 반영하고 원문 백업은 로컬에 보관한다.
5. **재조회** — Jira에 저장된 라벨과 본문을 읽고 `epic_standard.py validate --epic KEY`를 확인한다. 본문만 반영됐거나 필수 라벨이 미확정이면 그 상태를 밝힌다. 결과는 Epic 링크, 라벨 변경/유지, 검증 결과만 짧게 남긴다.

상세 규칙은 필요한 경우에만 읽는다.

- 양식은 `references/template.md`, 완료보고와 주간 보고는 `references/completion-report.md`.
- 인바운드·원장·상시 운영 Epic은 해당 구조를 유지한다. CDETEAM-160의 완료보고 예외와 필수 라벨 rubric은 기존 기준을 따른다.
