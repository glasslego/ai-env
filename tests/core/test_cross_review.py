"""push 전 교차 에이전트 리뷰 요청 계약."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

# isort: split
from ai_env.core.cross_review import (
    build_prompt,
    parse_verdict,
    push_range,
    request_review,
    reviewer_command,
)
from ai_env.core.session_journal import Agent, JournalEntry, list_entries, save_entry


def git(project: Path, *arguments: str) -> str:
    return subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *arguments],
        cwd=project,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()


def commit(project: Path, name: str, text: str) -> str:
    (project / name).write_text(text, encoding="utf-8")
    git(project, "add", name)
    git(project, "commit", "-q", "-m", f"feat: {name}")
    return git(project, "rev-parse", "HEAD")


@pytest.fixture()
def repo(tmp_path: Path) -> Path:
    """origin/main 뒤에 push할 커밋 1개가 있는 저장소."""
    project = tmp_path / "ai-env"
    project.mkdir()
    git(project, "init", "-q", "-b", "main")
    commit(project, "base.txt", "base\n")
    git(project, "update-ref", "refs/remotes/origin/main", "HEAD")
    commit(project, "feature.py", "VALUE = 1\n")
    return project


def fake_runner(text: str, calls: list[tuple[Agent, str]]):  # type: ignore[no-untyped-def]
    def run(reviewer: Agent, project: Path, prompt: str, timeout: int) -> str:
        calls.append((reviewer, prompt))
        return text

    return run


def test_reviewer_commands_are_read_only(tmp_path: Path) -> None:
    codex = reviewer_command("codex", tmp_path, tmp_path / "out.md")
    assert codex[:2] == ["codex", "exec"]
    assert codex[codex.index("--sandbox") + 1] == "read-only"
    assert codex[-1] == "-"  # 지시문은 표준 입력
    claude = reviewer_command("claude", tmp_path, tmp_path / "out.md")
    assert "--print" in claude
    assert claude[claude.index("--permission-mode") + 1] == "default"
    assert "Edit" in claude[claude.index("--disallowedTools") + 1]
    assert "Write" in claude[claude.index("--disallowedTools") + 1]


def test_parse_verdict_uses_last_line_and_defaults_to_changes() -> None:
    assert parse_verdict("ok\nVERDICT: approved") == "approved"
    assert parse_verdict("VERDICT: approved\n수정\nVERDICT: changes-requested") == (
        "changes-requested"
    )
    assert parse_verdict("VERDICT: approved\n미확인 조건") == "changes-requested"
    assert parse_verdict("판정 줄 없음") == "changes-requested"


def test_request_records_review_as_other_agent_with_parent(repo: Path, tmp_path: Path) -> None:
    root = tmp_path / "logs"
    work = save_entry(
        JournalEntry(cwd=str(repo), agent="claude", task="SPEC-019/TASK-01", summary="구현"),
        root,
    )
    calls: list[tuple[Agent, str]] = []
    result = request_review(
        repo,
        "claude",
        root=root,
        task="SPEC-019/TASK-01",
        parent=work["path"],
        runner=fake_runner("## 결론\n문제 없음\nVERDICT: approved", calls),
    )
    assert result["reviewer"] == "codex"
    assert result["verdict"] == "approved"
    reviewer, prompt = calls[0]
    assert reviewer == "codex"
    assert "feature.py" in prompt
    assert "+VALUE = 1" in prompt
    (row,) = list_entries(repo, root, kind="review")
    assert row["agent"] == "codex"
    assert row["report_status"] == "approved"
    assert row["parent"] == f"[[{Path(work['path']).stem}]]"
    assert row["head"] == git(repo, "rev-parse", "HEAD")
    assert "문제 없음" in Path(str(row["path"])).read_text(encoding="utf-8")
    # 리뷰어용 전체 diff 파일은 요청마다 따로 만들고 리뷰가 끝나면 지운다.
    assert "ai-env-review-" in prompt
    assert not list((repo / ".git").glob("ai-env-review-*.diff"))


def test_prompt_includes_previous_reviews_and_fixes_of_same_task(
    repo: Path, tmp_path: Path
) -> None:
    root = tmp_path / "logs"
    first = request_review(
        repo,
        "codex",
        root=root,
        task="T",
        runner=fake_runner("- [medium] a.py:1 이름 충돌\nVERDICT: changes-requested", []),
    )
    assert first["reviewer"] == "claude"
    save_entry(
        JournalEntry(
            cwd=str(repo),
            agent="codex",
            kind="fix",
            task="T",
            parent=first["path"],
            summary="이름 충돌 지적은 반려: 다른 모듈 범위라 충돌 없음",
        ),
        root,
    )
    calls: list[tuple[Agent, str]] = []
    commit(repo, "more.py", "MORE = 2\n")
    request_review(
        repo, "codex", root=root, task="T", runner=fake_runner("VERDICT: approved", calls)
    )
    prompt = calls[0][1]
    assert "이름 충돌" in prompt
    assert "반려: 다른 모듈 범위" in prompt


def test_build_prompt_without_history_says_none(repo: Path) -> None:
    base, head = push_range(repo)
    prompt = build_prompt(repo, "claude", base, head, "", "")
    assert "VERDICT: approved" in prompt
    assert "## 같은 task의 이전 리뷰·반영 기록\n없음" in prompt


def test_request_refuses_uncommitted_changes_and_empty_range(repo: Path, tmp_path: Path) -> None:
    (repo / "dirty.py").write_text("x = 1\n", encoding="utf-8")
    with pytest.raises(ValueError, match="커밋하지 않은 변경"):
        request_review(repo, "claude", root=tmp_path / "logs", runner=fake_runner("", []))
    (repo / "dirty.py").unlink()
    git(repo, "update-ref", "refs/remotes/origin/main", "HEAD")
    with pytest.raises(ValueError, match="push할 커밋이 없다"):
        request_review(repo, "claude", root=tmp_path / "logs", runner=fake_runner("", []))


def test_reviewer_failure_is_recorded_as_blocked(repo: Path, tmp_path: Path) -> None:
    root = tmp_path / "logs"

    def fail(reviewer: Agent, project: Path, prompt: str, timeout: int) -> str:
        raise RuntimeError("codex 리뷰 실행 실패(exit 1): 401 Unauthorized")

    with pytest.raises(RuntimeError, match="401"):
        request_review(repo, "claude", root=root, runner=fail)
    (row,) = list_entries(repo, root, kind="review")
    assert row["report_status"] == "blocked"


@pytest.mark.parametrize("commit_change", [False, True])
def test_review_cannot_approve_a_changed_target(
    repo: Path, tmp_path: Path, commit_change: bool
) -> None:
    """리뷰 도중 파일 또는 HEAD가 바뀌면 승인 결과도 blocked로 기록한다."""
    root = tmp_path / "logs"
    original_head = git(repo, "rev-parse", "HEAD")

    def concurrent_change(reviewer: Agent, project: Path, prompt: str, timeout: int) -> str:
        if commit_change:
            commit(project, "concurrent.py", "VALUE = 2\n")
        else:
            (project / "feature.py").write_text("VALUE = 2\n", encoding="utf-8")
        return "VERDICT: approved"

    with pytest.raises(RuntimeError, match="리뷰 중 HEAD 또는 작업 파일"):
        request_review(repo, "codex", root=root, runner=concurrent_change)
    (row,) = list_entries(repo, root, kind="review")
    assert row["report_status"] == "blocked"
    assert original_head[:12] in Path(str(row["path"])).read_text(encoding="utf-8")


def test_hook_script_skips_reviewer_sessions(tmp_path: Path) -> None:
    repo_root = Path(__file__).resolve().parents[2]
    script = repo_root / ".claude" / "hooks" / "session_journal.sh"
    result = subprocess.run(
        ["bash", str(script), "codex"],
        input='{"hook_event_name": "Stop"}',
        env={"AI_ENV_REVIEW_RUN": "1", "AI_ENV_DIR": str(tmp_path), "PATH": "/usr/bin:/bin"},
        capture_output=True,
        text=True,
        check=True,
    )
    assert result.stdout.strip() == "{}"


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])


def test_diff_file_failure_is_recorded_as_blocked(repo: Path, tmp_path: Path) -> None:
    """전체 diff 파일을 쓰지 못해도 blocked 기록을 남긴다."""
    from unittest.mock import patch

    root = tmp_path / "logs"
    with (
        patch.object(Path, "write_text", side_effect=PermissionError("denied")),
        pytest.raises(RuntimeError),
    ):
        request_review(repo, "claude", root=root, runner=fake_runner("", []))
    (row,) = list_entries(repo, root, kind="review")
    assert row["report_status"] == "blocked"
