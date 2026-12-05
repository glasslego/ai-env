"""ai-env push 전 리뷰 게이트.

push 범위 커밋이 셀프·교차 에이전트 리뷰(`review`)와 리뷰 반영(`fix`) 기록으로 덮였는지 확인한다.
리뷰를 실행하지 않고 기록만 읽는다. 리뷰 요청은 `cross_review.py`.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from .cross_review import RECORD_SCAN_LIMIT, ZERO_REF, push_range, range_commits
from .session_archives import read_entry_text
from .session_journal import list_entries
from .session_storage import git_output, resolve_project

# `ai-env review request`가 남기는 교차 리뷰 기록의 범위 줄.
RANGE_LINE = re.compile(r"^- 범위: `([0-9a-f]+)\.\.([0-9a-f]+)`", re.MULTILINE)

# 판정을 낸 리뷰만 센다. blocked(리뷰어 실행 실패)는 리뷰로 인정하지 않는다.
COUNTED_REVIEW_STATUSES = frozenset({"approved", "changes-requested"})
REVIEW_AGENTS = ("claude", "codex")


def _covers_range(project: Path, row: dict[str, Any], base_sha: str) -> bool:
    """교차 리뷰 기록이면 그 리뷰의 기준 커밋이 push 기준과 같거나 그 조상인지 확인한다.

    범위 줄이 없는 기록(수동 셀프 리뷰)은 끝 커밋 기준으로만 판단한다.
    """
    try:
        text = read_entry_text(Path(str(row["path"])))
    except (OSError, ValueError):
        return False
    match = RANGE_LINE.search(text)
    if not match:
        return True
    review_base = match.group(1)
    if base_sha.startswith(review_base):
        return True
    try:
        git_output(project, "merge-base", "--is-ancestor", review_base, base_sha, strict=True)
    except ValueError:
        return False
    return True


def check_push(
    project: Path,
    root: Path | None = None,
    *,
    base: str | None = None,
    head: str = "HEAD",
) -> list[str]:
    """push 범위가 셀프·교차 리뷰와 반영 기록으로 덮였는지 검사한다.

    통과 조건:
    - push 범위 커밋에 Claude·Codex의 approved/changes-requested review가 각각 1개 이상.
    - changes-requested review마다 그 기록을 parent로 둔 fix 기록이 있음.
    - 교차 리뷰 기록의 범위가 push 범위 전체를 덮음.
    - 에이전트별 최신 review가 blocked가 아님.
    - push할 끝 커밋에 판정 있는 review 또는 그 review에 연결된 fix 기록이 있음(마지막 리뷰·반영 뒤 추가 커밋 없음).

    Args:
        project: 저장소 경로.
        root: 선택적 기록 저장소.
        base: 원격 기준 ref. 없거나 0 ref면 `origin/main`.
        head: push할 ref.

    Returns:
        실패 사유 목록. 비어 있으면 통과.
    """
    if head == ZERO_REF:
        return []  # 원격 브랜치 삭제 push
    project = resolve_project(project)
    base_sha, head_sha = push_range(project, base, head)
    commits = set(range_commits(project, base_sha, head_sha))
    if not commits:
        return []
    records = [
        row
        for row in list_entries(project, root, limit=RECORD_SCAN_LIMIT)
        if row.get("kind") in ("review", "fix") and row.get("head") in commits
    ]
    problems = []
    reviews = []
    partial = set()
    for row in records:
        if row["kind"] != "review" or row.get("report_status") not in COUNTED_REVIEW_STATUSES:
            continue
        if _covers_range(project, row, base_sha):
            reviews.append(row)
        else:
            partial.add(row.get("agent"))
    for agent in REVIEW_AGENTS:
        if not any(row.get("agent") == agent for row in reviews):
            note = " (push 범위 일부만 검토한 리뷰만 있음)" if agent in partial else ""
            problems.append(f"{agent} 리뷰 기록이 push 범위에 없음{note}")
            continue
        latest = max(
            (
                row
                for row in records
                if row["kind"] == "review"
                and row.get("agent") == agent
                and _covers_range(project, row, base_sha)
            ),
            key=lambda row: str(row.get("created", "")),
        )
        if latest.get("report_status") not in COUNTED_REVIEW_STATUSES:
            problems.append(f"{agent}의 최신 리뷰가 판정 없이 끝남(blocked): {latest['path']}")
    review_links = {f"[[{Path(str(row['path'])).stem}]]" for row in reviews}
    valid_fixes = [
        row
        for row in records
        if row["kind"] == "fix"
        and row.get("report_status") != "blocked"
        and str(row.get("parent")) in review_links
    ]
    fixed = {str(row.get("parent")) for row in valid_fixes}
    for row in reviews:
        if row["report_status"] == "changes-requested":
            if f"[[{Path(str(row['path'])).stem}]]" not in fixed:
                problems.append(f"반영(fix) 기록 없는 changes-requested 리뷰: {row['path']}")
    head_evidence = [
        row
        for row in records
        if row.get("head") == head_sha and (row in reviews or row in valid_fixes)
    ]
    if not head_evidence:
        problems.append(
            f"push할 커밋 {head_sha[:12]}에 review/fix 기록이 없음(마지막 리뷰 뒤 커밋)"
        )
    return problems
