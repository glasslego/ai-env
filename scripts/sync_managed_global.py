"""Publish committed ai-env preferences and common assets on Git updates."""

from __future__ import annotations

import argparse
import fcntl
import hashlib
import json
import subprocess
from pathlib import Path

from ai_env.core.codex_skills import normalize_skill_markdown_for_codex
from ai_env.core.file_io import atomic_write
from ai_env.core.preferences import sync_agent_preferences
from ai_env.core.sync import (
    _collect_agent_sources,
    _iter_skill_dirs,
    sync_agent_instructions,
)

ROOT = Path(__file__).resolve().parents[1]
GROUPS = {
    "instructions": (
        ".claude/global/CLAUDE.md",
        ".claude/rules",
        ".claude/guides",
        ".codex/rules",
    ),
    "preferences": ("config/agent_preferences.json",),
    "assets": (
        ".claude/hooks",
        ".codex/hooks",
        ".claude/commands",
        ".claude/agents",
        "megan-harness/agents",
        "megan-harness/skills",
    ),
}
HOOK = """#!/bin/sh
# Managed by scripts/sync_managed_global.py
root=$(git rev-parse --show-toplevel) || exit 1
exec "$root/.venv/bin/python" "$root/scripts/sync_managed_global.py"
"""


def git(*args: str) -> str:
    """Run Git in the canonical ai-env checkout."""
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()


def install_hooks() -> None:
    """Register commit and fast-forward hooks without replacing local hooks."""
    directory = ROOT / git("rev-parse", "--git-path", "hooks")
    targets = [directory / name for name in ("post-commit", "post-merge")]
    for path in targets:
        if path.is_symlink() or (path.exists() and path.read_text() != HOOK):
            raise ValueError(f"Existing Git hook requires integration: {path}")
    for path in targets:
        if not path.exists():
            atomic_write(path, HOOK.encode())
        path.chmod(0o755)


def publish_file(source: Path, target: Path, content: bytes | None = None) -> None:
    """Replace a changed regular file and keep its executable status."""
    if source.is_symlink() or target.is_symlink():
        return
    payload = source.read_bytes() if content is None else content
    if target.is_file() and target.read_bytes() == payload:
        return
    mode = (target if target.exists() else source).stat().st_mode & 0o777
    atomic_write(target, payload)
    target.chmod(mode)


def publish_assets(head: str, paths: tuple[str, ...]) -> None:
    """Copy managed files and personal skills while preserving team links."""
    tracked = set(git("ls-tree", "-r", "--name-only", head, "--", *paths).splitlines())
    home = Path.home()
    profiles = [
        home / name for name in (".claude", ".claude-personal", ".codex", ".codex-personal")
    ]
    for profile in profiles:
        if not profile.is_dir():
            continue
        claude = profile.name.startswith(".claude")
        hooks = {
            Path(name).name: ROOT / name
            for name in sorted(tracked)
            if name.startswith((".claude/hooks/", ".codex/hooks/"))
            and name.endswith(".sh")
            and (not claude or name.startswith(".claude/"))
        }
        for name, source in hooks.items():
            target = profile / "hooks" / name
            # Preserve optional hooks that are absent in this profile.
            if target.is_file():
                publish_file(source, target)
        files = [(profile / "agents" / p.name, p) for p in _collect_agent_sources(ROOT)]
        files.extend(
            (profile / "commands" / Path(name).name, ROOT / name)
            for name in tracked
            if name.startswith(".claude/commands/") and name.endswith(".md")
        )
        for target, source in files:
            if str(source.relative_to(ROOT)) in tracked:
                publish_file(source, target)
    skill_profiles = [*profiles, home / ".agents"]
    for skill in _iter_skill_dirs(ROOT / "megan-harness/skills"):
        prefix = skill.relative_to(ROOT).as_posix() + "/"
        if prefix + "SKILL.md" not in tracked:
            continue
        assets = [name for name in tracked if name.startswith(prefix)]
        for profile in skill_profiles:
            target = profile / "skills" / skill.name
            if target.is_symlink():
                continue
            for name in assets:
                relative = name.removeprefix(prefix)
                source = ROOT / name
                content = None
                if (
                    relative == "SKILL.md"
                    and not source.is_symlink()
                    and not profile.name.startswith(".claude")
                ):
                    content = normalize_skill_markdown_for_codex(
                        source.read_text(), skill.name
                    ).encode()
                publish_file(source, target / relative, content)


def sync(*, dry_run: bool = False) -> None:
    """Retry changed groups until they publish successfully."""
    if git("branch", "--show-current") != "main":
        raise ValueError("Managed global sync requires ai-env main")
    state = ROOT / git("rev-parse", "--git-path", "ai-env-global-sync.json")
    with state.with_suffix(".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        applied = json.loads(state.read_text()) if state.exists() else {}
        head = git("rev-parse", "HEAD")
        for group, paths in GROUPS.items():
            tree = git("ls-tree", "-r", head, "--", *paths)
            digest = hashlib.sha256(tree.encode()).hexdigest()
            if applied.get(group) == digest:
                continue
            if git("status", "--porcelain", "--untracked-files=all", "--", *paths):
                print(f"ai-env global: {group} pending (uncommitted source changes)")
                continue
            if dry_run:
                print(f"ai-env global: would sync {group}")
                continue
            if group == "instructions":
                if not sync_agent_instructions():
                    raise ValueError("Global instruction source unavailable")
            elif group == "preferences":
                sync_agent_preferences()
            else:
                publish_assets(head, paths)
            applied[group] = digest
            atomic_write(state, json.dumps(applied).encode())
            print(f"ai-env global: synced {group}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--install", action="store_true")
    mode.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    if args.install:
        install_hooks()
    sync(dry_run=args.dry_run)
