"""Claude·Codex 공용 PreToolUse 훅(security_guard.sh)의 차단 범위 검증."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

_HOOK = Path(__file__).resolve().parents[2] / ".claude" / "hooks" / "security_guard.sh"


def _run(command: str, payload_obj: dict | None = None) -> int:
    payload = json.dumps(payload_obj or {"tool_name": "Bash", "tool_input": {"command": command}})
    return subprocess.run(
        ["bash", str(_HOOK)], input=payload, capture_output=True, text=True, check=False
    ).returncode


@pytest.mark.parametrize(
    "command",
    [
        "rm -rf /",
        "rm -rf /*",
        "rm -rf ~",
        "rm -rf ~/*",
        "rm -rf $HOME",
        'rm -rf "$HOME"',
        "rm -rf /private/tmp/build",
        "rm -rf build",
        "rm -fr build",
        "rm -Rf build",
        "rm -r -f build",
        "rm -f -r build",
        "rm --recursive --force build",
        "sudo rm -rf build",
        "cd /tmp && rm -rfv build",
        "find . -name x -exec rm -rf {} +",
        "rm -r build",
        "rm -R build",
        "rm -ri build",
        "rm --recursive build",
        "ls && rm -r build",
        "echo x | xargs rm -r",
        "out=$(rm -r build)",
        "git branch -D develop",
        "git -C /repo branch -D master",
        "git branch -d feature develop",
        "cd /repo && git branch -m master main",
        "git push origin --delete develop",
        "git push -d origin master",
        "git push origin :develop",
        "git update-ref -d refs/heads/master",
        "kubectl -n ranking delete pod x",
        "kubectl --context stage delete deploy y",
        "hdfs dfs -D fs.trash.interval=0 -rm /tmp/x",
    ],
)
def test_blocks_recursive_rm_and_protected_branch_deletion(command: str) -> None:
    assert _run(command) == 2


@pytest.mark.parametrize(
    "command",
    [
        "rm -f build.log",
        "rm build.log",
        "git rm --cached file",
        "git rm -r --cached dir",
        'grep -rn "rm -rf" bin/',
        "echo docs-rf",
        "kubectl delete pod x -n ranking",
        "kubectl -n ranking get pods",
        "hdfs dfs -rm /tmp/x",
        "git branch -D CDETEAM-1234",
        "git branch -D developer",
        "git branch -f feature origin/develop",
        "git push origin develop",
        "git push --force-with-lease=CDETEAM-1:abc origin CDETEAM-1",
    ],
)
def test_allows_ordinary_paths_and_branches(command: str) -> None:
    assert _run(command) == 0


@pytest.mark.parametrize(
    "payload",
    [
        {"tool_name": "exec_command", "tool_input": {"cmd": "git branch -D develop"}},
        {"tool_name": "shell", "tool_input": {"command": ["git", "branch", "-D", "master"]}},
        {"tool_name": "unified_exec", "tool_input": {"command": "rm -r build"}},
    ],
)
def test_blocks_codex_shell_event_formats(payload: dict) -> None:
    assert _run("", payload) == 2


def test_ignores_non_shell_tools() -> None:
    payload = {"tool_name": "Read", "tool_input": {"command": "git branch -D develop"}}
    assert _run("", payload) == 0
