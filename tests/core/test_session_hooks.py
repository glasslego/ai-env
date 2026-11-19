"""공용 wrapper와 도구별 배포 설정을 실제 입력으로 검증."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

# isort: split
from ai_env.core.session_journal import list_entries
from ai_env.core.sync import JOURNAL_HOOK_TIMEOUT_SECONDS, _codex_hooks_json


def test_hook_wrapper_uses_event_cwd_not_shell_cwd(tmp_path: Path) -> None:
    repo = Path(__file__).resolve().parents[2]
    project = tmp_path / "경로 공백"
    project.mkdir()
    env = {
        **os.environ,
        "AI_ENV_DIR": str(repo),
        "AI_ENV_SESSION_LOG_DIR": str(tmp_path / "logs"),
        "AI_ENV_SESSION_STATE_DIR": str(tmp_path / "state"),
    }
    script = repo / ".claude" / "hooks" / "session_journal.sh"
    for event in (
        {"hook_event_name": "UserPromptSubmit", "prompt": '이름에 따옴표 "와 줄바꿈\n'},
        {"hook_event_name": "Stop", "last_assistant_message": "검증: pytest 통과"},
    ):
        result = subprocess.run(
            ["bash", str(script), "claude"],
            cwd=repo,
            env=env,
            input=json.dumps({"cwd": str(project), "session_id": "s", **event}),
            text=True,
            capture_output=True,
            check=True,
        )
        assert json.loads(result.stdout) == {}
    rows = list_entries(project, tmp_path / "logs")
    assert len(rows) == 1
    assert rows[0]["agent"] == "claude"
    assert rows[0]["cwd"] == str(project)


@pytest.mark.parametrize("cmux_enabled", [False, True])
def test_recorder_in_both_profiles_and_codex_event_timeouts(cmux_enabled: bool) -> None:
    repo = Path(__file__).resolve().parents[2]
    for profile in ("settings.json.template", "settings.personal.json.template"):
        config = json.loads((repo / ".claude" / "global" / profile).read_text())
        for event in ("SessionStart", "UserPromptSubmit", "Stop", "SessionEnd"):
            assert [
                hook["timeout"]
                for group in config["hooks"][event]
                for hook in group["hooks"]
                if "session_journal.sh" in hook["command"] and "claude" in hook["command"]
            ] == [JOURNAL_HOOK_TIMEOUT_SECONDS]
    config = json.loads(_codex_hooks_json(Path("/tmp/with space"), cmux_enabled=cmux_enabled))
    for event in ("SessionStart", "UserPromptSubmit", "Stop", "SessionEnd"):
        journal = [
            hook
            for group in config["hooks"][event]
            for hook in group["hooks"]
            if "session_journal.sh" in hook["command"] and "codex" in hook["command"]
        ]
        # Codex 제품 경계: SessionEnd만 최대 3초이며 일반 기록 제한은 유지한다.
        expected_timeout = 3 if event == "SessionEnd" else JOURNAL_HOOK_TIMEOUT_SECONDS
        assert [hook["timeout"] for hook in journal] == [expected_timeout]
    assert all(
        hook["timeout"] == 3 for group in config["hooks"]["SessionEnd"] for hook in group["hooks"]
    )


def test_hook_module_entry_keeps_json_contract(tmp_path: Path) -> None:
    env = {
        **os.environ,
        "AI_ENV_SESSION_LOG_DIR": str(tmp_path / "logs"),
        "AI_ENV_SESSION_STATE_DIR": str(tmp_path / "state"),
    }
    command = [sys.executable, "-m", "ai_env.core.session_hooks", "--agent", "claude"]
    # hook 스크립트가 쓰는 모듈 진입점도 CLI와 같은 JSON 계약을 지킨다.
    payload = {
        "hook_event_name": "UserPromptSubmit",
        "session_id": "s",
        "cwd": str(tmp_path),
        "prompt": "요청",
    }
    done = subprocess.run(
        command, input=json.dumps(payload), capture_output=True, text=True, env=env
    )
    assert (done.returncode, json.loads(done.stdout)) == (0, {})
    failed = subprocess.run(command, input="not JSON", capture_output=True, text=True, env=env)
    assert failed.returncode == 0
    assert "not JSON" not in failed.stdout
    assert "systemMessage" in json.loads(failed.stdout)


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])
