"""SessionEnd 훅의 명시적 인계 보호 범위 검증."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

_HOOK = Path(__file__).resolve().parents[2] / ".claude" / "hooks" / "session_end.sh"
EXPLICIT = "# Handoff\n- Checkpoint: explicit\n- Branch: {branch}\n- Head: {head}\n- cwd: {cwd}\n\n직접 쓴 인계\n"


def _repo(tmp_path: Path, branch: str) -> Path:
    repo = tmp_path / "repo"
    repo.mkdir()
    for args in (
        ("init", "-q", "-b", branch),
        ("config", "user.email", "t@example.com"),
        ("config", "user.name", "t"),
        ("commit", "-q", "--allow-empty", "-m", "init"),
    ):
        subprocess.run(["git", *args], cwd=repo, check=True)
    return repo


def _run_hook(repo: Path, home: Path) -> None:
    env = dict(os.environ, HOME=str(home))
    env.pop("AI_ENV_REVIEW_RUN", None)
    subprocess.run(
        ["bash", str(_HOOK)],
        cwd=repo,
        input='{"session_id":"newsession123"}',
        text=True,
        env=env,
        check=True,
        capture_output=True,
    )


@pytest.mark.parametrize(
    ("checkpoint_branch", "same_head", "kept"),
    [("main", True, True), ("other", True, False), ("main", False, False)],
)
def test_explicit_handoff_kept_only_for_same_work(
    tmp_path: Path, checkpoint_branch: str, same_head: bool, kept: bool
) -> None:
    repo = _repo(tmp_path, "main")
    head = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=repo, text=True, capture_output=True, check=True
    ).stdout.strip()
    latest = repo / ".claude" / "handoff" / "latest.md"
    latest.parent.mkdir(parents=True)
    latest.write_text(
        EXPLICIT.format(branch=checkpoint_branch, head=head if same_head else "0" * 40, cwd=repo)
    )

    _run_hook(repo, tmp_path / "home")

    assert ("직접 쓴 인계" in latest.read_text()) is kept
    archived = list((latest.parent / "archive").glob("*.md"))
    assert bool(archived) is not kept
    index = (tmp_path / "home" / ".claude" / "handoffs" / "index.jsonl").read_text()
    assert str(latest) in index


def test_review_session_writes_nothing(tmp_path: Path) -> None:
    repo = _repo(tmp_path, "main")
    env = dict(os.environ, HOME=str(tmp_path / "home"), AI_ENV_REVIEW_RUN="1")
    subprocess.run(["bash", str(_HOOK)], cwd=repo, input="{}", text=True, env=env, check=True)
    assert not (repo / ".claude").exists()
    assert not (tmp_path / "home" / "work").exists()
