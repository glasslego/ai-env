#!/bin/bash
# Sync the two team sources through the existing ai-env skill installer.
set -eu
cd "$(dirname "$0")/.."
export GIT_TERMINAL_PROMPT=0
state=$(git rev-parse --git-path ai-env-team-skills)
revision=
for repo in cde-skills cde-ranking-skills; do
    branch=$(git -C "$repo" symbolic-ref --short -q HEAD || true)
    git -C "$repo" fetch --quiet origin refs/heads/develop:refs/remotes/origin/develop
    if [ "$branch" = develop ]; then
        git -C "$repo" merge-base --is-ancestor HEAD origin/develop || {
            echo "$repo: local develop diverges from origin/develop" >&2
            exit 1
        }
        if [ "$(git -C "$repo" rev-parse HEAD)" != "$(git -C "$repo" rev-parse origin/develop)" ]; then
            git -C "$repo" -c merge.autoStash=false merge --ff-only origin/develop
        fi
    elif [ "$repo" = cde-skills ]; then
        echo "$repo: develop is not checked out" >&2
        exit 1
    fi
    revision="$revision $branch $(git -C "$repo" rev-parse HEAD origin/develop)"
done
if [ -f "$state" ] && [ "$(cat "$state")" = "$revision" ]; then
    echo 'Team skills already current.'
    exit 0
fi
overlay=.claude/worktrees/cde-ranking-skills-rebased
if [ -d "$overlay" ]; then
    test -f "$overlay/.git" && ! git -C "$overlay" symbolic-ref -q HEAD &&
        test -z "$(git -C "$overlay" status --porcelain --ignored)" || {
        echo 'Ranking sync worktree contains local state. Retaining it.' >&2
        exit 1
    }
fi
.venv/bin/ai-env sync --skills-only --skills-include cde-skills --skills-include cde-ranking-skills
printf '%s\n' "$revision" > "$state"
