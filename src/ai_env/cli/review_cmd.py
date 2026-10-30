"""ai-env push 전 교차 에이전트 리뷰 CLI."""

from pathlib import Path
from typing import cast

import click

from ..core.cross_review import REVIEW_TIMEOUT_SECONDS, request_review
from ..core.session_journal import Agent
from . import console, main


@main.group("review")
@click.option(
    "--project",
    type=click.Path(exists=True, file_okay=False, path_type=Path),
    default=Path.cwd,
    help="리뷰할 저장소 경로",
)
@click.option(
    "--root", type=click.Path(file_okay=False, path_type=Path), help="공용 기록 저장소 경로"
)
@click.pass_context
def review(ctx: click.Context, project: Path, root: Path | None) -> None:
    """push 전 셀프·교차 에이전트 리뷰를 요청하고 기록한다."""
    ctx.obj = (project, root)


@review.command("request")
@click.option(
    "--author",
    type=click.Choice(["claude", "codex"]),
    required=True,
    help="변경을 작성한 에이전트. 리뷰는 상대 에이전트가 한다.",
)
@click.option("--base", default=None, help="push 기준 ref (기본 origin/main)")
@click.option("--task", default="", help="Spec/Task 식별자. 같은 task의 이전 review/fix를 전달")
@click.option("--parent", default="", help="리뷰 대상 work 기록 절대경로")
@click.option(
    "--timeout", type=click.IntRange(60), default=REVIEW_TIMEOUT_SECONDS, show_default=True
)
@click.pass_obj
def request(
    context: tuple[Path, Path | None],
    author: str,
    base: str | None,
    task: str,
    parent: str,
    timeout: int,
) -> None:
    """상대 에이전트를 읽기 전용으로 실행해 리뷰 결과를 review 기록으로 저장."""
    project, root = context
    try:
        result = request_review(
            project,
            cast(Agent, author),
            root=root,
            base=base,
            task=task,
            parent=parent,
            timeout=timeout,
        )
    except (OSError, ValueError, RuntimeError) as error:
        raise click.ClickException(str(error)) from error
    console.print_json(data=result)
