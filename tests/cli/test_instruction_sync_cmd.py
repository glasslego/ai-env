"""지침 배포가 팀 저장소·시크릿 동기화에 의존하지 않는지 검증한다."""

from pathlib import Path
from unittest.mock import patch

import pytest
from ai_env.cli import main
from click.testing import CliRunner


@pytest.mark.parametrize("dry_run", [False, True])
def test_instruction_sync_is_isolated(tmp_path: Path, dry_run: bool) -> None:
    """팀 경로가 깨져 있어도 양쪽 지침 배포와 dry-run을 제공한다."""
    source = tmp_path / "repo" / ".claude"
    (source / "global").mkdir(parents=True)
    (source / "global" / "CLAUDE.md").write_text("# Shared\n")
    (source / "rules").mkdir()
    (source / "rules" / "journal.md").write_text("---\nalways: true\n---\n# Journal\n")
    (source / "guides").mkdir()
    (source / "guides" / "review.md").write_text("# Review\n")
    (source.parent / "cde-ranking-skills").symlink_to(tmp_path / "missing")
    home = tmp_path / "home"
    with (
        patch("ai_env.core.sync.get_project_root", return_value=source.parent),
        patch("pathlib.Path.home", return_value=home),
        patch("ai_env.cli.sync_cmd.get_secrets_manager", side_effect=AssertionError("secrets")),
        patch("ai_env.cli.sync_cmd._update_team_skill_repos", side_effect=AssertionError("git")),
    ):
        args = ["sync", "--instructions-only"] + (["--dry-run"] if dry_run else [])
        result = CliRunner().invoke(main, args)
    assert result.exit_code == 0, result.output
    if dry_run:
        assert not home.exists()
        return
    for folder, filename in ((".claude", "CLAUDE.md"), (".codex", "AGENTS.md")):
        root = home / folder
        assert (root / filename).read_text().startswith("# Shared\n")
        assert (root / "guides/review.md").read_text() == "# Review\n"
        assert (root / "rules/journal.md").exists()
        assert (home / f"{folder}-personal" / filename).resolve() == root / filename
        assert not (root / "skills").exists()
        assert not (root / "settings.json").exists()


def test_instruction_sync_rejects_conflicting_scope() -> None:
    """범위 옵션을 혼합해 의도와 다르게 배포하지 않는다."""
    result = CliRunner().invoke(main, ["sync", "--instructions-only", "--skills-only"])
    assert result.exit_code == 2
