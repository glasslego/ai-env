"""sync 명령어"""

from __future__ import annotations

from pathlib import Path

import click

from ..core import get_project_root, get_secrets_manager, load_mcp_config
from ..core.sync import (
    _update_team_skill_repos,
    sync_agent_instructions,
    sync_claude_global_config,
    sync_codex_global_config,
)
from ..mcp import MCPConfigGenerator
from . import console, main


@main.command()
@click.option("--dry-run", is_flag=True, help="실제 저장하지 않고 미리보기")
@click.option(
    "--instructions-only",
    is_flag=True,
    help="Claude·Codex 지침·rules·guides만 배포 (팀 저장소·인증·설정 제외)",
)
@click.option(
    "--preferences-only", is_flag=True, help="Claude·Codex 선호만 병합 (모델·인증·권한 보존)"
)
@click.option("--claude-only", is_flag=True, help="Claude 글로벌 설정만 동기화")
@click.option("--mcp-only", is_flag=True, help="MCP 설정만 동기화")
@click.option("--skills-only", is_flag=True, help="스킬만 동기화 (빠른 동기화용)")
@click.option("--skills-all", is_flag=True, help="모든 팀 스킬(cde-*skills) 포함")
@click.option(
    "--skills-include",
    multiple=True,
    help="추가/강제 포함할 팀 스킬 디렉토리 (예: --skills-include cde-extra-skills). 여러 번 사용 가능.",
)
@click.option(
    "--skills-exclude",
    multiple=True,
    help="제외할 팀 스킬 디렉토리 (예: --skills-exclude cde-ranking-skills). 여러 번 사용 가능.",
)
def sync(
    dry_run: bool,
    instructions_only: bool,
    preferences_only: bool,
    claude_only: bool,
    mcp_only: bool,
    skills_only: bool,
    skills_all: bool,
    skills_include: tuple[str, ...],
    skills_exclude: tuple[str, ...],
) -> None:
    """설정 파일 동기화 (ai-env → 각 대상)"""
    if preferences_only:
        if any(
            (
                instructions_only,
                claude_only,
                mcp_only,
                skills_only,
                skills_all,
                skills_include,
                skills_exclude,
            )
        ):
            raise click.UsageError("--preferences-only는 다른 범위 옵션과 함께 사용할 수 없습니다.")
        from ..core.preferences import sync_agent_preferences

        try:
            preference_targets = sync_agent_preferences(dry_run=dry_run)
        except (OSError, ValueError) as error:
            raise click.ClickException(
                "선호 설정을 배포하지 못했습니다. 원본과 대상 설정의 구문·접근 권한을 확인하세요."
            ) from error
        for preference_target in preference_targets:
            console.print(f"{'Would sync' if dry_run else 'Synced'}: {preference_target}")
        if not preference_targets:
            console.print("선호 설정이 이미 정본과 같습니다.")
        return

    if instructions_only:
        if any((claude_only, mcp_only, skills_only, skills_all, skills_include, skills_exclude)):
            raise click.UsageError(
                "--instructions-only는 다른 범위 옵션과 함께 사용할 수 없습니다."
            )
        instruction_results = sync_agent_instructions(dry_run=dry_run)
        if not instruction_results:
            raise click.ClickException("글로벌 지침 원본을 찾을 수 없습니다.")
        for name, target in instruction_results.items():
            console.print(f"{'Would sync' if dry_run else 'Synced'}: {name} → {target}")
        return

    # --skills-all: 모든 cde-*skills 포함
    # include=None(필터 없음) + exclude=[](빈 리스트=아무것도 제외 안 함)
    # → _collect_skill_sources가 team skills 스캔 분기 진입 + 전부 포함
    effective_include = list(skills_include) or None
    effective_exclude = list(skills_exclude) or None
    if skills_all:
        effective_include = None
        effective_exclude = []

    project_root = get_project_root()

    # 팀 스킬 레포 최신화 (include/exclude/all 옵션이 있을 때만)
    _has_team_skills = effective_include is not None or effective_exclude is not None
    if _has_team_skills and not dry_run:
        pull_results = _update_team_skill_repos(
            project_root,
            skills_include=effective_include,
            skills_exclude=effective_exclude,
        )
        if pull_results:
            console.print("[bold]📥 Team skills git pull (develop)...[/bold]")
            for name, status in pull_results.items():
                icon = "✓" if "failed" not in status else "✗"
                color = "green" if "failed" not in status else "red"
                console.print(f"  [{color}]{icon}[/{color}] {name}: {status}")
            console.print()

    # --skills-only: 스킬만 빠르게 동기화 (hooks/startup용)
    if skills_only:
        from ..core.codex_skills import copy_skill_tree_for_codex
        from ..core.sync import _sync_skills_merged

        action = "Would sync" if dry_run else "Synced"
        console.print("[bold]🔄 Skills-only sync...[/bold]")
        # ~/.agents/skills/는 Codex 0.125+ 통합 스킬 위치이므로 정규화 사본 필요
        skill_targets = [
            ("Claude", Path.home() / ".claude" / "skills", None),
            ("Codex", Path.home() / ".codex" / "skills", copy_skill_tree_for_codex),
            ("Agents", Path.home() / ".agents" / "skills", copy_skill_tree_for_codex),
        ]
        for label, target_dir, copy_fn in skill_targets:
            desc, _ = _sync_skills_merged(
                project_root,
                target_dir,
                dry_run,
                skills_include=effective_include,
                skills_exclude=effective_exclude,
                copy_fn=copy_fn,
            )
            console.print(f"  [green]✓[/green] {label}: {action} {desc} → {target_dir}")
        return

    console.print("[bold]🔄 Syncing AI environment configurations...[/bold]\n")

    sm = get_secrets_manager()
    project_root = get_project_root()

    # .env 파일 존재 확인
    if not sm.env_file.exists():
        console.print(f"[yellow]⚠ Warning: .env file not found at {sm.env_file}[/yellow]")
        console.print("[dim]💡 Tip: Create .env file - 'cp .env.example .env' then edit it[/dim]\n")

    # 일반 sync에도 중앙 비밀 파일 배포를 포함한다. skills-only는 위에서 종료한다.
    if (project_root / ".env").is_file():
        from ..core.env_sync import sync_env_files

        try:
            env_targets = sync_env_files(project_root, dry_run=dry_run)
        except (OSError, ValueError) as error:
            raise click.ClickException(str(error)) from error
        for env_target in env_targets:
            console.print(f"  {'Would sync' if dry_run else 'Synced'}: {env_target}")

    # 필수 환경변수 확인 (MCP 동기화 시)
    if not claude_only:
        mcp_config = load_mcp_config()
        missing_vars = []
        for name, server in mcp_config.mcp_servers.items():
            if server.enabled:
                if server.type == "sse" and server.url_env:
                    if not sm.get(server.url_env):
                        missing_vars.append(f"{name}: {server.url_env}")
                elif server.env_keys:
                    for key in server.env_keys:
                        if not sm.get(key):
                            missing_vars.append(f"{name}: {key}")

        if missing_vars:
            console.print("[yellow]⚠ Warning: Missing environment variables:[/yellow]")
            for var in missing_vars[:5]:
                console.print(f"  - {var}")
            if len(missing_vars) > 5:
                console.print(f"  ... and {len(missing_vars) - 5} more")
            console.print(f"\n[dim]💡 Tip: Edit {sm.env_file} to add missing variables[/dim]\n")

    console.print(f"[dim]Source: {project_root}[/dim]\n")

    action = "Would sync" if dry_run else "Synced"

    if not mcp_only:
        console.print("[bold cyan]📁 Claude Code Global Config[/bold cyan]")
        console.print("[dim]   ai-env/.claude → ~/.claude[/dim]")
        claude_results = sync_claude_global_config(
            dry_run=dry_run,
            skills_include=effective_include,
            skills_exclude=effective_exclude,
        )

        if not claude_results:
            console.print("  [yellow]○ No files to sync (source directory empty)[/yellow]")
        else:
            for name, file_path in claude_results.items():
                console.print(f"  [green]✓[/green] {action} {name}")
                console.print(f"    → {file_path}")

        # Codex CLI 글로벌 설정 동기화
        console.print("\n[bold cyan]📁 Codex CLI Global Config[/bold cyan]")
        console.print(
            "[dim]   ai-env/.claude/global/CLAUDE.md + merged skills → ~/.codex/AGENTS.md, ~/.codex/skills[/dim]"
        )
        codex_results = sync_codex_global_config(
            dry_run=dry_run,
            skills_include=effective_include,
            skills_exclude=effective_exclude,
        )
        if not codex_results:
            console.print("  [yellow]○ No files to sync (source not found)[/yellow]")
        else:
            for name, file_path in codex_results.items():
                console.print(f"  [green]✓[/green] {action} {name}")
                console.print(f"    → {file_path}")

    if claude_only:
        if not dry_run:
            console.print("\n[bold green]✓ Claude global config sync complete![/bold green]")
        return

    # MCP 설정 동기화
    console.print("\n[bold cyan]🔌 AI Tools Configuration[/bold cyan]")
    generator = MCPConfigGenerator(sm)

    try:
        results: dict[str, Path] = generator.save_all(dry_run=dry_run)

        for name in sorted(results.keys()):
            path: Path = results[name]
            console.print(f"  [green]✓[/green] {action} {name}")
            console.print(f"    → {str(path)}")

        # .env.example 자동 생성
        from ..core.env_example import save_env_example

        env_example_path = save_env_example(dry_run=dry_run)
        if env_example_path:
            console.print(f"\n  [green]✓[/green] {action} .env.example")
            console.print(f"    → {env_example_path}")

        if not dry_run:
            console.print("\n[bold green]✓ Sync complete![/bold green]")
            console.print(
                "\n[dim]💡 Tip: Run 'source ./generated/shell_exports.sh' to load env vars[/dim]"
            )
    except Exception as e:
        console.print(f"\n[red]✗ Error during sync: {e}[/red]")
        raise
