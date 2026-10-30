"""ai-env review CLI 오류 계약."""

import subprocess
from pathlib import Path

import pytest
from click.testing import CliRunner

# isort: split
from ai_env.cli import main


def test_request_reports_empty_push_range_without_traceback(tmp_path: Path) -> None:
    project = tmp_path / "repo"
    project.mkdir()
    for arguments in (
        ["init", "-q", "-b", "main"],
        ["commit", "-q", "--allow-empty", "-m", "base"],
        ["update-ref", "refs/remotes/origin/main", "HEAD"],
    ):
        subprocess.run(
            ["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *arguments],
            cwd=project,
            check=True,
        )
    result = CliRunner().invoke(
        main,
        [
            "review",
            "--project",
            str(project),
            "--root",
            str(tmp_path / "logs"),
            "request",
            "--author",
            "claude",
        ],
    )
    assert result.exit_code == 1
    assert "push할 커밋이 없다" in result.output


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])
