"""모델·인증·권한과 분리한 Claude·Codex 개인 선호 설정 배포."""

from __future__ import annotations

import json
import tempfile
import tomllib
from pathlib import Path
from typing import Any, Literal

from .config import get_project_root
from .file_io import atomic_write

PROTECTED_KEYS = {
    "model",
    "model_reasoning_effort",
    "model_provider",
    "env",
    "permissions",
    "hooks",
    "mcp_servers",
    "mcpServers",
    "approval_policy",
    "sandbox_mode",
}
BACKUP_KEEP = 10


def load_preferences(
    agent: Literal["claude", "codex"], project_root: Path | None = None
) -> dict[str, Any]:
    """정본 JSON에서 선호만 읽고 실행 권한·모델 변경 키를 차단한다."""
    source = (project_root or get_project_root()) / "config" / "agent_preferences.json"
    if not source.is_file():
        return {}
    source_data = json.loads(source.read_text())
    if not isinstance(source_data, dict):
        raise ValueError("Agent preferences must be a JSON object")
    data = source_data.get(agent, {})
    if not isinstance(data, dict) or PROTECTED_KEYS.intersection(data):
        raise ValueError("Agent preferences must exclude model, credentials and permissions")
    return data


def render_codex_preferences() -> str:
    """한 단계 TOML 테이블과 scalar 선호를 기존 직렬화 규칙으로 출력한다."""
    prefs = load_preferences("codex")
    lines = [
        f"{key} = {json.dumps(value)}"
        for key, value in prefs.items()
        if not isinstance(value, dict)
    ]
    for section, values in prefs.items():
        if isinstance(values, dict):
            lines.extend(["", f"[{section}]"])
            lines.extend(f"{key} = {json.dumps(value)}" for key, value in values.items())
    content = "\n".join(lines) + "\n"
    tomllib.loads(content)
    return content


def preference_targets() -> list[tuple[Literal["claude", "codex"], Path]]:
    """배포·검사에 공통으로 사용하는 프로필과 설정 경로를 반환한다.

    프로필 디렉터리가 없는 대상은 제외해 쓰지 않는 프로필을 새로 만들지 않는다.
    """
    home = Path.home()
    candidates: list[tuple[Literal["claude", "codex"], Path]] = [
        ("claude", home / folder / "settings.json") for folder in (".claude", ".claude-personal")
    ]
    legacy = home / ".claude/settings.enterprise.json"
    if legacy.is_file():
        candidates.append(("claude", legacy))
    candidates.extend(
        ("codex", home / folder / "config.toml") for folder in (".codex", ".codex-personal")
    )
    return [(agent, path) for agent, path in candidates if path.parent.is_dir()]


def _backup(target: Path, content: str, backups: Path) -> None:
    """설정 파일별 비공개 백업을 만들고 최근 BACKUP_KEEP개만 남긴다."""
    backups.mkdir(parents=True, exist_ok=True, mode=0o700)
    prefix = f"{target.parent.name}--{target.name}-"
    with tempfile.NamedTemporaryFile(
        prefix=prefix, suffix=".bak", dir=backups, delete=False
    ) as stream:
        atomic_write(Path(stream.name), content.encode())
    history = sorted(backups.glob(f"{prefix}*.bak"), key=lambda p: p.stat().st_mtime_ns)
    for old in history[:-BACKUP_KEEP]:
        old.unlink(missing_ok=True)


def sync_agent_preferences(dry_run: bool = False) -> list[Path]:
    """전 대상 구문을 먼저 확인한 뒤 백업하고 선호 키만 원자적으로 병합한다.

    Args:
        dry_run: 파일·디렉터리·백업을 만들지 않고 바뀔 대상만 반환.

    Returns:
        내용이 바뀌는(dry_run이면 바뀔) 설정 경로. 이미 일치하는 대상은 제외하고
        같은 symlink 대상은 한 번만 기록한다.

    Raises:
        ValueError: 선호에 보호 키가 있거나 대상 설정의 구문이 잘못된 경우.
        OSError: 백업 또는 파일 저장 실패.
    """
    from ..mcp.generator import MCPConfigGenerator

    claude = load_preferences("claude")
    codex = render_codex_preferences()
    home = Path.home()
    plans: dict[Path, tuple[str, str]] = {}
    for agent, path in preference_targets():
        target = path.resolve()
        if target in plans:
            continue
        old = target.read_text() if target.exists() else ""
        if agent == "claude":
            data = json.loads(old) if old.strip() else {}
            if not isinstance(data, dict):
                raise ValueError("Claude settings must be a JSON object")
            data.update(claude)
            new = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
        else:
            tomllib.loads(old)
            new = MCPConfigGenerator.merge_codex_config(old, codex)
            tomllib.loads(new)
        plans[target] = old, new
    changed = {target: (old, new) for target, (old, new) in plans.items() if old != new}
    if not dry_run:
        backups = home / ".ai-env/backups/agent-preferences"
        for target, (old, new) in changed.items():
            if target.exists():
                _backup(target, old, backups)
            atomic_write(target, new.encode())
    return list(changed)
