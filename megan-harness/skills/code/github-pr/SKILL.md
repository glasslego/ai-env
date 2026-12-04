---
name: github-pr
description: 현재 브랜치의 변경사항으로 GitHub PR 을 생성한다. 사용자가 "/pr", "PR 만들어", "pr create", "올려줘" 등을 말하면 트리거. 제목/본문은 spec/task 커밋 메시지 + git log 에서 자동 도출. pr-evaluator 가 통과한 후 호출 권장.
---

# GitHub PR

> Origin: jackie-skills 패턴 + Claude Code 기본 PR 템플릿. `gh pr create` 위 thin wrapper.

## When to invoke

- 사용자가 PR 생성 의사: "PR 만들자", "올려줘", "/pr"
- branch-guard + pr-evaluator 통과 후
- push 직후 자동 후속 (옵션)

## 동작

1. CDE Jira·NOJIRA 작업 PR은 이 스크립트로 생성한다. 예약 정기 머지 PR 제목은 공용 문서 규칙을 따른다.
2. base는 지정값을 우선하고, 생략하면 `develop` 또는 기본 브랜치를 사용한다.
3. `--title` 또는 첫 커밋 제목에서 요약을 구해 `[CDETEAM-1234] 작업 제목`으로 맞춘다. 제목 이슈 키가 브랜치와 다르면 생성 전에 중단한다.
4. `--body-file`·`--body`를 사용하거나 커밋에서 본문을 만든다.
5. 미리보기와 본문 검증 후 필요 시 push하고 PR을 생성한다. 생성 후 저장된 제목과 base를 확인한다.

## 실행

```bash
~/.claude/skills/github-pr/scripts/create.sh
~/.claude/skills/github-pr/scripts/create.sh --base main
~/.claude/skills/github-pr/scripts/create.sh --title "..." --body-file PR.md
~/.claude/skills/github-pr/scripts/create.sh --draft
~/.claude/skills/github-pr/scripts/create.sh --dry-run    # 본문만 보여주고 종료
```

## 본문 템플릿 (자동)

```markdown
## Summary
- {commit-1 first line}
- {commit-2 first line}
- {commit-N first line}

## Test plan
- [ ] {auto-detected: pytest / npm test / 변경 파일 기반 추론}
- [ ] manual smoke test

🤖 Generated with [Claude Code](https://claude.com/claude-code)
```

## Out of scope

- 리뷰어 자동 지정 → 필요 시 `--reviewer` 직접 전달
- PR 머지 → 별도 작업 (gh pr merge 직접)
- 브랜치 생성 → git-branch 스킬

## 의존성

- `gh` CLI 가 설치/인증되어 있어야 함
- gh 미설치 시 명확한 에러 + 설치 안내
