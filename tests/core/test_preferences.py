"""개인 선호 배포의 범위·원본 보존·실패 경계를 검증한다."""

import json
import tomllib
from pathlib import Path

import pytest
from ai_env.cli import main
from ai_env.core.preferences import sync_agent_preferences
from click.testing import CliRunner


@pytest.fixture()
def setup_preferences(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Path, Path]:
    """격리된 정본과 회사/개인 프로필을 만든다."""
    root = tmp_path / "repo"
    (root / "config").mkdir(parents=True)
    (root / "config/agent_preferences.json").write_text(
        json.dumps(
            {
                "claude": {"spinnerTipsEnabled": False},
                "codex": {"model_verbosity": "low", "tui": {"animations": False}},
            }
        )
    )
    home = tmp_path / "home"
    for folder in [".claude", ".claude-personal", ".codex", ".codex-personal"]:
        (home / folder).mkdir(parents=True)
    for folder in [".claude", ".claude-personal"]:
        (home / folder / "settings.json").write_text(
            json.dumps(
                {
                    "model": "keep",
                    "permissions": {"defaultMode": "ask"},
                    "env": {"PRIVATE": "keep"},
                }
            )
        )
    (home / ".codex/config.toml").write_text(
        'model = "keep"\napproval_policy = "on-request"\n[features]\nmemories = true\n[tui]\ncustom_state = true\n'
    )
    (home / ".codex-personal/config.toml").symlink_to(home / ".codex/config.toml")
    monkeypatch.setattr("ai_env.core.preferences.get_project_root", lambda: root)
    monkeypatch.setattr(Path, "home", lambda: home)
    return root, home


def test_preferences_preserve_profiles_and_symlink(setup_preferences: tuple[Path, Path]) -> None:
    """양쪽 프로필의 인증·모델·권한과 앱 내부 상태를 보존한다."""
    _, home = setup_preferences
    before = json.loads((home / ".claude/settings.json").read_text())
    targets = sync_agent_preferences()
    assert len(targets) == 3
    for folder in [".claude", ".claude-personal"]:
        data = json.loads((home / folder / "settings.json").read_text())
        assert data.pop("spinnerTipsEnabled") is False
        assert data == before
    codex = tomllib.loads((home / ".codex/config.toml").read_text())
    assert codex["model"] == "keep"
    assert codex["approval_policy"] == "on-request"
    assert codex["features"]["memories"] is True
    assert codex["tui"] == {"custom_state": True, "animations": False}
    assert (home / ".codex-personal/config.toml").is_symlink()
    backups = list((home / ".ai-env/backups/agent-preferences").glob("*.bak"))
    assert len(backups) == 3
    assert all(p.stat().st_mode & 0o077 == 0 for p in backups)
    assert sync_agent_preferences(dry_run=True) == []
    assert sync_agent_preferences() == []
    assert len(list((home / ".ai-env/backups/agent-preferences").glob("*.bak"))) == 3


def test_preferences_skip_missing_profile_and_prune_backups(
    setup_preferences: tuple[Path, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    """없는 프로필은 만들지 않고 설정 파일별 백업은 보존 개수만 남긴다."""
    root, home = setup_preferences
    (home / ".claude-personal/settings.json").unlink()
    (home / ".claude-personal").rmdir()
    monkeypatch.setattr("ai_env.core.preferences.BACKUP_KEEP", 1)
    source = root / "config/agent_preferences.json"
    for value in (False, True):
        data = json.loads(source.read_text())
        data["claude"]["spinnerTipsEnabled"] = value
        source.write_text(json.dumps(data))
        sync_agent_preferences()
    assert not (home / ".claude-personal").exists()
    backups = home / ".ai-env/backups/agent-preferences"
    assert len(list(backups.glob(".claude--settings.json-*.bak"))) == 1


def test_preferences_dry_run_and_preflight(setup_preferences: tuple[Path, Path]) -> None:
    """미리보기는 무변경이고 한 대상의 구문 오류는 전체 쓰기를 막는다."""
    _, home = setup_preferences
    target = home / ".claude/settings.json"
    original = target.read_bytes()
    sync_agent_preferences(dry_run=True)
    assert target.read_bytes() == original
    assert not (home / ".ai-env").exists()
    (home / ".codex/config.toml").write_text('model = "broken')
    with pytest.raises(tomllib.TOMLDecodeError, match="Unterminated"):
        sync_agent_preferences()
    assert target.read_bytes() == original
    assert not (home / ".ai-env").exists()


def test_preferences_reject_model_override(setup_preferences: tuple[Path, Path]) -> None:
    """선호 원본에 모델 변경 키를 넣어도 실제 설정에 도달하지 않는다."""
    root, home = setup_preferences
    (root / "config/agent_preferences.json").write_text(
        '{"claude": {"model": "changed"}, "codex": {}}'
    )
    with pytest.raises(ValueError, match="exclude"):
        sync_agent_preferences()
    assert not (home / ".ai-env").exists()


def test_preferences_cli_isolated_and_scope_validation(
    setup_preferences: tuple[Path, Path],
) -> None:
    """명령은 모델·MCP 생성 없이 선호만 처리하며 범위 혼합을 거절한다."""
    result = CliRunner().invoke(main, ["sync", "--preferences-only", "--dry-run"])
    assert result.exit_code == 0, result.output
    assert CliRunner().invoke(main, ["sync", "--preferences-only", "--mcp-only"]).exit_code == 2
