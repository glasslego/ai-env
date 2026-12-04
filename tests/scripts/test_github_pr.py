"""PR 생성 시 실제 gh 호출에 전달되는 제목과 실패 경로를 확인한다."""

import os
import subprocess
from pathlib import Path

import pytest

SCRIPT = (
    Path(__file__).resolve().parents[2] / "megan-harness/skills/code/github-pr/scripts/create.sh"
)


@pytest.mark.parametrize(
    ("branch", "commit", "title", "expected"),
    [
        ("CDETEAM-2763", "커밋 요약", "CDETEAM-2763_ForMe 갱신", "[CDETEAM-2763] ForMe 갱신"),
        ("CDETEAM-2763", "커밋 요약", "[CDETEAM-2763]ForMe 갱신", "[CDETEAM-2763] ForMe 갱신"),
        ("CDETEAM-2763", "[CDETEAM-2763] 기존 제목", "", "[CDETEAM-2763] 기존 제목"),
        (
            "CDETEAM-NOJIRA-2026120416",
            "테스트 변경",
            "",
            "[CDETEAM-NOJIRA-2026120416] 테스트 변경",
        ),
        ("feat/CDE-123-task", "기능 수정", "", "[CDE-123] 기능 수정"),
        ("feature/improve", "기능 수정", "사용자 제목", "사용자 제목"),
        ("CDETEAM-2763", "커밋 요약", "[CDETEAM-2764] 다른 이슈", None),
    ],
)
def test_create_pr_title(
    tmp_path: Path, branch: str, commit: str, title: str, expected: str | None
) -> None:
    """작업 PR을 정규화하고 브랜치와 다른 이슈 키는 요청 전에 거부한다."""

    def git(*args: str) -> None:
        subprocess.run(["git", *args], cwd=tmp_path, capture_output=True, check=True)

    git("init", "-b", "main")
    git("config", "user.name", "Test")
    git("config", "user.email", "test@example.com")
    git("commit", "--allow-empty", "-m", "base")
    git("switch", "-c", branch)
    git("commit", "--allow-empty", "-m", commit)
    git("branch", "--set-upstream-to", "main")
    gh = tmp_path / "gh"
    gh.write_text('#!/bin/sh\nprintf "%s\\n" "$@" > "$PR_ARGS"\n')
    gh.chmod(0o755)
    received = tmp_path / "args"
    args = ["bash", str(SCRIPT), "--base", "main", "--body", "검증"]
    if title:
        args += ["--title", title]

    result = subprocess.run(
        args,
        cwd=tmp_path,
        env={**os.environ, "PATH": f"{tmp_path}:{os.environ['PATH']}", "PR_ARGS": str(received)},
        text=True,
        capture_output=True,
    )

    if expected is None:
        assert result.returncode == 2
        assert "브랜치" in result.stderr
        assert not received.exists()
    else:
        assert result.returncode == 0, result.stderr
        assert received.read_text().splitlines() == [
            "pr",
            "create",
            "--base",
            "main",
            "--title",
            expected,
            "--body",
            "검증",
        ]
