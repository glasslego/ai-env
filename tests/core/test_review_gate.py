"""push 전 셀프·교차 리뷰 게이트 계약."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

# isort: split
from ai_env.core.cross_review import ZERO_REF
from ai_env.core.review_gate import check_push
from ai_env.core.session_journal import JournalEntry, save_entry


def git(project: Path, *arguments: str) -> str:
    return subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *arguments],
        cwd=project,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()


def commit(project: Path, name: str) -> None:
    (project / name).write_text(f"{name}\n", encoding="utf-8")
    git(project, "add", name)
    git(project, "commit", "-q", "-m", name)


def record(project: Path, root: Path, agent: str, kind: str, status: str, parent: str = "") -> str:
    entry = JournalEntry(
        cwd=str(project),
        agent=agent,  # type: ignore[arg-type]
        kind=kind,  # type: ignore[arg-type]
        status=status,  # type: ignore[arg-type]
        parent=parent,
        summary=f"{agent} {kind} {status}",
        title=f"{agent}-{kind}-{status}",
    )
    return save_entry(entry, root)["path"]


@pytest.fixture()
def repo(tmp_path: Path) -> Path:
    project = tmp_path / "ai-env"
    project.mkdir()
    git(project, "init", "-q", "-b", "main")
    commit(project, "base.txt")
    git(project, "update-ref", "refs/remotes/origin/main", "HEAD")
    commit(project, "feature.py")
    return project


def test_passes_with_self_and_cross_reviews_at_head(repo: Path, tmp_path: Path) -> None:
    root = tmp_path / "logs"
    record(repo, root, "claude", "review", "approved")  # 셀프 리뷰
    record(repo, root, "codex", "review", "approved")  # 교차 리뷰
    assert check_push(repo, root) == []


def test_reports_missing_reviews_and_uncovered_head(repo: Path, tmp_path: Path) -> None:
    root = tmp_path / "logs"
    problems = check_push(repo, root)
    assert "claude 리뷰 기록이 push 범위에 없음" in problems
    assert "codex 리뷰 기록이 push 범위에 없음" in problems
    assert any("review/fix 기록이 없음" in problem for problem in problems)


def test_blocked_review_does_not_count(repo: Path, tmp_path: Path) -> None:
    root = tmp_path / "logs"
    record(repo, root, "claude", "review", "approved")
    record(repo, root, "codex", "review", "blocked")
    assert check_push(repo, root) == ["codex 리뷰 기록이 push 범위에 없음"]


def test_changes_requested_needs_fix_record_at_new_head(repo: Path, tmp_path: Path) -> None:
    root = tmp_path / "logs"
    record(repo, root, "claude", "review", "approved")
    cross = record(repo, root, "codex", "review", "changes-requested")
    commit(repo, "fix.py")
    problems = check_push(repo, root)
    assert any("반영(fix) 기록 없는" in problem for problem in problems)
    assert any("review/fix 기록이 없음" in problem for problem in problems)
    record(repo, root, "claude", "fix", "needs-review", parent=cross)
    assert check_push(repo, root) == []


def test_commits_after_last_review_block_push(repo: Path, tmp_path: Path) -> None:
    root = tmp_path / "logs"
    record(repo, root, "claude", "review", "approved")
    record(repo, root, "codex", "review", "approved")
    commit(repo, "late.py")
    problems = check_push(repo, root)
    assert len(problems) == 1
    assert "마지막 리뷰 뒤 커밋" in problems[0]


def test_reviews_of_already_pushed_commits_do_not_count(repo: Path, tmp_path: Path) -> None:
    root = tmp_path / "logs"
    record(repo, root, "claude", "review", "approved")
    record(repo, root, "codex", "review", "approved")
    git(repo, "update-ref", "refs/remotes/origin/main", "HEAD")
    commit(repo, "next.py")
    assert len(check_push(repo, root)) == 3


def test_empty_range_zero_refs_and_pre_commit_refs(repo: Path, tmp_path: Path) -> None:
    root = tmp_path / "logs"
    head = git(repo, "rev-parse", "HEAD")
    assert check_push(repo, root, base=head, head=head) == []
    assert check_push(repo, root, head=ZERO_REF) == []  # 원격 브랜치 삭제
    # 새 브랜치 push(원격 ref 없음)는 origin/main 기준으로 본다.
    assert len(check_push(repo, root, base=ZERO_REF, head=head)) == 3


def test_cli_check_uses_pre_commit_env_and_fails_with_reasons(repo: Path, tmp_path: Path) -> None:
    from ai_env.cli import main
    from click.testing import CliRunner

    head = git(repo, "rev-parse", "HEAD")
    arguments = ["review", "--project", str(repo), "--root", str(tmp_path / "logs"), "check"]
    runner = CliRunner()
    result = runner.invoke(main, arguments, env={"PRE_COMMIT_FROM_REF": head})
    assert result.exit_code == 0
    assert "리뷰 게이트 통과" in result.output
    result = runner.invoke(main, arguments)
    assert result.exit_code == 1
    assert "codex 리뷰 기록이 push 범위에 없음" in result.output


def test_project_rules_and_pre_push_hook_describe_review_procedure() -> None:
    project = Path(__file__).resolve().parents[2]
    for name in ("CLAUDE.md", "AGENTS.md"):
        text = (project / name).read_text(encoding="utf-8")
        assert "## push 전 리뷰 (SPEC-019)" in text
        for command in ('--title "셀프 리뷰"', "ai-env review request", "--kind fix --parent"):
            assert command in text, f"{name}: {command}"
        assert "ai-env review check" in text
    config = (project / ".pre-commit-config.yaml").read_text(encoding="utf-8")
    assert "entry: .venv/bin/ai-env review check" in config


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])


def test_blocked_review_at_head_does_not_cover_new_commit(repo: Path, tmp_path: Path) -> None:
    root = tmp_path / "logs"
    record(repo, root, "claude", "review", "approved")
    record(repo, root, "codex", "review", "approved")
    commit(repo, "late.py")
    record(repo, root, "codex", "review", "blocked")
    problems = check_push(repo, root)
    assert any("마지막 리뷰 뒤 커밋" in problem for problem in problems)


def test_latest_blocked_cross_review_blocks_push(repo: Path, tmp_path: Path) -> None:
    root = tmp_path / "logs"
    record(repo, root, "codex", "review", "approved")
    commit(repo, "late.py")
    record(repo, root, "claude", "review", "approved")
    record(repo, root, "codex", "review", "blocked")
    problems = check_push(repo, root)
    assert any("codex의 최신 리뷰" in problem for problem in problems)


def test_fix_must_link_to_counted_review(repo: Path, tmp_path: Path) -> None:
    root = tmp_path / "logs"
    record(repo, root, "claude", "review", "approved")
    cross = record(repo, root, "codex", "review", "changes-requested")
    commit(repo, "fix.py")
    record(repo, root, "claude", "fix", "blocked", parent=cross)
    record(repo, root, "claude", "fix", "needs-review")
    problems = check_push(repo, root)
    assert any("반영(fix) 기록 없는" in problem for problem in problems)
    assert any("review/fix 기록이 없음" in problem for problem in problems)


def test_cross_review_of_partial_range_does_not_count(repo: Path, tmp_path: Path) -> None:
    root = tmp_path / "logs"
    commit(repo, "second.py")
    last_parent = git(repo, "rev-parse", "HEAD~1")
    head = git(repo, "rev-parse", "HEAD")
    record(repo, root, "claude", "review", "approved")
    entry = JournalEntry(
        cwd=str(repo),
        agent="codex",
        kind="review",
        status="approved",
        summary=f"- 범위: `{last_parent[:12]}..{head[:12]}` (1 commits)\n",
        title="codex-partial",
    )
    save_entry(entry, root)
    problems = check_push(repo, root)
    assert any("push 범위 일부만 검토한 리뷰만 있음" in problem for problem in problems)
    record(repo, root, "codex", "review", "approved")  # 전체 범위 리뷰가 생기면 통과
    assert check_push(repo, root) == []


def test_partial_approval_cannot_clear_blocked_full_review(repo: Path, tmp_path: Path) -> None:
    root = tmp_path / "logs"
    head = git(repo, "rev-parse", "HEAD")
    base = git(repo, "rev-parse", "origin/main")
    record(repo, root, "codex", "review", "approved")
    commit(repo, "late.py")
    new_head = git(repo, "rev-parse", "HEAD")
    record(repo, root, "claude", "review", "approved")
    for status, start in (("blocked", base), ("approved", head)):
        save_entry(
            JournalEntry(
                cwd=str(repo),
                agent="codex",
                kind="review",
                status=status,  # type: ignore[arg-type]
                summary=f"- 범위: `{start[:12]}..{new_head[:12]}` (n commits)\n",
                title=f"codex-{status}",
            ),
            root,
        )
    problems = check_push(repo, root)
    assert any("codex의 최신 리뷰" in problem for problem in problems)
