"""Synchronization logic for ai-env."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import yaml

from .codex_skills import copy_skill_tree_for_codex
from .config import get_project_root, load_settings
from .preferences import load_preferences
from .secrets import get_secrets_manager

# cmux 훅 스크립트 파일명
_CMUX_HOOK_SCRIPT = "cmux_notify.sh"
# 일반 기록 hook 제한. Codex SessionEnd는 제품의 별도 상한을 따른다.
JOURNAL_HOOK_TIMEOUT_SECONDS = 30
CODEX_SESSION_END_TIMEOUT_SECONDS = 3
CDE_RANKING_SKILLS = "cde-ranking-skills"
CDE_RANKING_BASE_BRANCH = "develop"
CDE_RANKING_BASE_REMOTE = "origin"
CDE_RANKING_REMOTE_BASE_REF = f"refs/remotes/{CDE_RANKING_BASE_REMOTE}/{CDE_RANKING_BASE_BRANCH}"
CDE_RANKING_SYNC_WORKTREE = "cde-ranking-skills-rebased"


def safe_copytree(src: Path, dst: Path) -> None:
    """기존 대상을 제거 후 디렉토리 트리 복사.

    rmtree + copytree 패턴을 통합한 유틸리티.
    """
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(src, dst)


def _sync_file(src: Path, dst: Path, dry_run: bool) -> tuple[str, int]:
    """단일 파일 동기화

    Args:
        src: 소스 파일 경로
        dst: 목적지 파일 경로
        dry_run: True면 실제 복사하지 않음

    Returns:
        (파일 이름, 복사된 파일 수)

    Raises:
        OSError: 파일 복사 실패 시
        PermissionError: 권한 오류 시
    """
    if not dry_run:
        try:
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
        except PermissionError as e:
            raise PermissionError(f"Permission denied copying {src} to {dst}") from e
        except OSError as e:
            raise OSError(f"Failed to copy {src} to {dst}: {e}") from e
    return src.name, 1


def _sync_md_files(src: Path, dst: Path, dry_run: bool) -> tuple[str, int]:
    """디렉토리 내 .md 파일만 동기화 (commands/ 디렉토리용)

    Args:
        src: 소스 디렉토리
        dst: 목적지 디렉토리
        dry_run: True면 실제 복사하지 않음

    Returns:
        (설명, 복사된 파일 수)
    """
    md_files = list(src.glob("*.md"))

    if not dry_run:
        dst.mkdir(parents=True, exist_ok=True)
        for md_file in md_files:
            shutil.copy2(md_file, dst / md_file.name)

    return f"{src.name}/ ({len(md_files)} files)", len(md_files)


def _sync_directory(src: Path, dst: Path, dry_run: bool) -> tuple[str, int]:
    """일반 디렉토리 동기화 (전체 복사)

    Args:
        src: 소스 디렉토리
        dst: 목적지 디렉토리
        dry_run: True면 실제 복사하지 않음

    Returns:
        (설명, 복사된 항목 수)
    """
    if not dry_run:
        safe_copytree(src, dst)

    return f"{src.name}/", 1


def _sync_hooks(
    src: Path, dst: Path, dry_run: bool, *, cmux_enabled: bool = True
) -> tuple[str, int]:
    """hooks 디렉토리 동기화 (전체 복사 + .sh 실행 권한 설정)

    Args:
        src: 소스 디렉토리
        dst: 목적지 디렉토리
        dry_run: True면 실제 복사하지 않음
        cmux_enabled: False면 cmux_notify.sh를 제외

    Returns:
        (설명, 복사된 항목 수)
    """
    sh_files = list(src.glob("*.sh"))
    if not cmux_enabled:
        sh_files = [f for f in sh_files if f.name != _CMUX_HOOK_SCRIPT]

    if not dry_run:
        safe_copytree(src, dst)
        # cmux 비활성화 시 복사된 cmux 스크립트 제거
        if not cmux_enabled:
            cmux_script = dst / _CMUX_HOOK_SCRIPT
            if cmux_script.exists():
                cmux_script.unlink()
        # .sh 파일에 실행 권한 부여
        for sh_file in dst.glob("*.sh"):
            sh_file.chmod(sh_file.stat().st_mode | 0o755)

    return f"hooks/ ({len(sh_files)} scripts)", len(sh_files)


def _sync_file_or_dir(
    src: Path, dst: Path, dry_run: bool = False, *, cmux_enabled: bool = True
) -> tuple[str, int]:
    """파일이나 디렉토리 동기화 (공통 로직)

    동기화 전략:
    - 파일: 단순 복사
    - commands/ 디렉토리: .md 파일만 복사
    - hooks/ 디렉토리: 전체 복사 + .sh 실행 권한 (cmux 조건부)
    - 기타 디렉토리: 전체 복사

    Args:
        src: 소스 경로
        dst: 목적지 경로
        dry_run: True면 실제 복사하지 않음
        cmux_enabled: hooks/ 동기화 시 cmux 스크립트 포함 여부

    Returns:
        (설명, 복사된 항목 수)
    """
    if not src.exists():
        return "", 0

    if src.is_file():
        return _sync_file(src, dst, dry_run)

    # 디렉토리 처리
    if src.name == "commands":
        return _sync_md_files(src, dst, dry_run)
    elif src.name == "hooks":
        return _sync_hooks(src, dst, dry_run, cmux_enabled=cmux_enabled)
    else:
        return _sync_directory(src, dst, dry_run)


def _extract_rule_paths(rule_file: Path) -> list[str]:
    """Claude rule frontmatter에서 조건부 적용 경로를 추출한다.

    Claude Code는 rule frontmatter의 ``paths`` 필드만 해석한다. Codex는
    동일한 기능이 없으므로 AGENTS.md에 경로 인덱스를 생성할 때 이 값을 사용한다.

    Args:
        rule_file: Markdown rule 파일.

    Returns:
        정규화된 glob 목록. frontmatter가 없거나 유효하지 않으면 빈 목록.
    """
    content = rule_file.read_text(encoding="utf-8")
    match = re.match(r"^---\s*\n(.*?)\n---(?:\s*\n|$)", content, re.DOTALL)
    if not match:
        return []

    try:
        frontmatter = yaml.safe_load(match.group(1))
    except yaml.YAMLError:
        return []
    if not isinstance(frontmatter, dict):
        return []

    paths = frontmatter.get("paths")
    if isinstance(paths, str):
        return [path.strip() for path in paths.split(",") if path.strip()]
    if isinstance(paths, list):
        return [path for path in paths if isinstance(path, str) and path]
    return []


def _build_rules_index(rules_dir: Path) -> str:
    """Codex AGENTS.md에 추가할 전역 rule 로딩 인덱스를 생성한다.

    Args:
        rules_dir: ai-env의 canonical ``.claude/rules`` 디렉토리.

    Returns:
        AGENTS.md에 추가할 Markdown. rule이 없으면 빈 문자열.
    """
    rule_files = sorted(rules_dir.rglob("*.md")) if rules_dir.is_dir() else []
    if not rule_files:
        return ""

    lines = [
        "",
        "## Global Rule Files",
        "",
        "Canonical rules are mirrored under `~/.codex/rules/`. Read every rule marked",
        "`always` before coding, and read path-matching rules before editing matching files.",
        "Project-local instructions take precedence when they are more specific.",
        "",
    ]
    for rule_file in rule_files:
        relative_path = rule_file.relative_to(rules_dir).as_posix()
        paths = _extract_rule_paths(rule_file)
        scope = ", ".join(f"`{path}`" for path in paths) if paths else "always"
        lines.append(f"- `~/.codex/rules/{relative_path}` — {scope}")

    return "\n".join(lines) + "\n"


def _update_team_skill_repos(
    project_root: Path,
    skills_include: list[str] | None = None,
    skills_exclude: list[str] | None = None,
) -> dict[str, str]:
    """팀 스킬 심링크의 실제 레포에서 git pull (develop 브랜치일 때만)

    Args:
        project_root: ai-env 프로젝트 루트
        skills_include: 포함할 팀 스킬 디렉토리 이름
        skills_exclude: 제외할 팀 스킬 디렉토리 이름

    Returns:
        {디렉토리명: 결과 메시지} 딕셔너리
    """
    results: dict[str, str] = {}

    for item in sorted(project_root.iterdir()):
        if not item.name.startswith("cde-") or not item.name.endswith("skills"):
            continue
        if not item.exists():  # broken symlink
            continue
        if skills_include is not None and item.name not in skills_include:
            continue
        if skills_exclude is not None and item.name in skills_exclude:
            continue

        repo_dir = item.resolve()
        if not (repo_dir / ".git").exists():
            results[item.name] = "not a git repo, skipped"
            continue

        try:
            # 현재 브랜치 확인 — develop일 때만 pull, 작업 브랜치는 그대로 sync
            branch_result = subprocess.run(
                ["git", "rev-parse", "--abbrev-ref", "HEAD"],
                cwd=repo_dir,
                capture_output=True,
                text=True,
                check=True,
            )
            current_branch = branch_result.stdout.strip()
            if current_branch == "develop":
                pull_result = subprocess.run(
                    ["git", "pull", "--ff-only"],
                    cwd=repo_dir,
                    capture_output=True,
                    text=True,
                    check=True,
                )
                output = pull_result.stdout.strip()
                if "Already up to date" in output:
                    results[item.name] = "already up to date"
                else:
                    results[item.name] = "updated"
            elif item.name == CDE_RANKING_SKILLS:
                results[item.name] = (
                    f"on branch '{current_branch}', sync uses develop-rebased worktree"
                )
            else:
                results[item.name] = f"on branch '{current_branch}', skipped pull"
        except subprocess.CalledProcessError as e:
            results[item.name] = f"failed: {e.stderr.strip()}"

    return results


# 정책상 무조건 동기화하는 핵심 팀 스킬 (skills_exclude 로만 옵트아웃 가능)
ALWAYS_TEAM_SKILLS = ("cde-skills", "cde-ranking-skills")

_SKILL_COPY_IGNORED_DIRS = frozenset(
    {
        ".git",
        ".mypy_cache",
        ".pytest_cache",
        ".ruff_cache",
        ".venv",
        "__pycache__",
        "build",
        "dist",
        "node_modules",
    }
)
_SKILL_COPY_LARGE_ARTIFACT_SUFFIXES = frozenset(
    {".db", ".sqlite", ".sqlite3", ".parquet", ".zip", ".html", ".json"}
)
_SKILL_COPY_MAX_ARTIFACT_BYTES = 5 * 1024 * 1024


def _skill_copy_ignore(directory: str, names: list[str]) -> set[str]:
    """스킬 복사 시 캐시/빌드 산출물과 큰 생성 파일을 제외."""
    ignored: set[str] = set()
    base = Path(directory)

    for name in names:
        path = base / name
        if path.is_dir():
            if name in _SKILL_COPY_IGNORED_DIRS:
                ignored.add(name)
            continue

        if path.suffix in {".pyc", ".pyo"}:
            ignored.add(name)
            continue

        if path.suffix in _SKILL_COPY_LARGE_ARTIFACT_SUFFIXES:
            try:
                if path.stat().st_size > _SKILL_COPY_MAX_ARTIFACT_BYTES:
                    ignored.add(name)
            except OSError:
                continue

    return ignored


def safe_copy_skill_tree(src: Path, dst: Path) -> None:
    """스킬 디렉토리를 복사하되 캐시와 큰 생성 산출물은 제외."""
    if dst.is_symlink():
        dst.unlink()
    elif dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(src, dst, ignore=_skill_copy_ignore)


def _git_stdout(repo: Path, args: list[str]) -> str:
    """Run git in repo and return stripped stdout."""
    result = subprocess.run(
        ["git", *args],
        cwd=repo,
        capture_output=True,
        text=True,
        check=True,
    )
    return result.stdout.strip()


def _git_ref_exists(repo: Path, ref: str) -> bool:
    """Return whether a git ref exists in repo."""
    result = subprocess.run(
        ["git", "rev-parse", "--verify", "--quiet", ref],
        cwd=repo,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=False,
    )
    return result.returncode == 0


def _fetch_git_remote_branch(repo: Path, remote: str, branch: str, target_ref: str) -> bool:
    """Fetch a remote branch into a local ref without checking it out."""
    if (
        subprocess.run(
            ["git", "remote", "get-url", remote],
            cwd=repo,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        ).returncode
        != 0
    ):
        return False

    result = subprocess.run(
        ["git", "fetch", "--quiet", remote, f"{branch}:{target_ref}"],
        cwd=repo,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=False,
    )
    return result.returncode == 0


def _cde_ranking_base_ref_for_sync(repo: Path) -> str | None:
    """Return the best available develop ref for cde-ranking sync."""
    _fetch_git_remote_branch(
        repo,
        CDE_RANKING_BASE_REMOTE,
        CDE_RANKING_BASE_BRANCH,
        CDE_RANKING_REMOTE_BASE_REF,
    )
    if _git_ref_exists(repo, CDE_RANKING_REMOTE_BASE_REF):
        return CDE_RANKING_REMOTE_BASE_REF
    if _git_ref_exists(repo, CDE_RANKING_BASE_BRANCH):
        return CDE_RANKING_BASE_BRANCH
    return None


def _remove_git_worktree(repo: Path, worktree: Path) -> None:
    """Remove the managed detached checkout only when it has no local state."""
    if not worktree.exists() and not worktree.is_symlink():
        return
    try:
        if (
            worktree.is_symlink()
            or not (worktree / ".git").is_file()
            or _git_stdout(worktree, ["rev-parse", "--abbrev-ref", "HEAD"]) != "HEAD"
            or _git_stdout(worktree, ["status", "--porcelain", "--ignored"])
        ):
            raise RuntimeError(f"Ranking sync worktree contains local state: {worktree}")
        # Git verifies this checkout belongs to repo and refuses locked or dirty worktrees.
        _git_stdout(repo, ["worktree", "remove", str(worktree)])
    except subprocess.CalledProcessError as error:
        raise RuntimeError(f"Cannot safely remove ranking sync worktree: {worktree}") from error


def _prepare_cde_ranking_skills_for_sync(project_root: Path, repo: Path) -> Path:
    """Return cde-ranking-skills repo path rebased onto develop for sync.

    The source repo worktree is never rebased in place. If the current branch is
    not develop, a detached temporary worktree is created under
    `.claude/worktrees/` and rebased onto `origin/develop` when available, with
    local `develop` as the fallback. An identical detached checkout is reused;
    otherwise the base commit is pinned before worktree preparation.
    """
    if not (repo / ".git").exists():
        return repo

    try:
        current_branch = _git_stdout(repo, ["rev-parse", "--abbrev-ref", "HEAD"])
    except subprocess.CalledProcessError:
        return repo

    if current_branch == CDE_RANKING_BASE_BRANCH:
        return repo
    base_ref = _cde_ranking_base_ref_for_sync(repo)
    if base_ref is None:
        return repo
    # 같은 develop 커밋이고 미커밋 변경이 없는 checkout만 원본을 그대로 사용한다.
    # 준비 중 다른 fetch가 ref를 갱신하더라도 검토한 commit을 기준으로 한다.
    base_commit = _git_stdout(repo, ["rev-parse", f"{base_ref}^{{commit}}"])
    if _git_stdout(repo, ["rev-parse", "HEAD"]) == base_commit and not _git_stdout(
        repo, ["status", "--porcelain"]
    ):
        return repo

    worktree = project_root / ".claude" / "worktrees" / CDE_RANKING_SYNC_WORKTREE
    worktree.parent.mkdir(parents=True, exist_ok=True)
    _remove_git_worktree(repo, worktree)

    created = False
    try:
        subprocess.run(
            ["git", "worktree", "add", "--detach", str(worktree), "HEAD"],
            cwd=repo,
            capture_output=True,
            text=True,
            check=True,
        )
        created = True
        subprocess.run(
            ["git", "rebase", base_commit],
            cwd=worktree,
            capture_output=True,
            text=True,
            check=True,
        )
    except subprocess.CalledProcessError as e:
        if created:
            subprocess.run(
                ["git", "rebase", "--abort"],
                cwd=worktree,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=False,
            )
            _remove_git_worktree(repo, worktree)
        detail = (e.stderr or e.stdout or str(e)).strip()
        raise RuntimeError(
            f"failed to prepare {CDE_RANKING_SKILLS} rebased on {CDE_RANKING_BASE_BRANCH}: {detail}"
        ) from e

    return worktree


def _team_repo_for_sync(project_root: Path, link: Path) -> Path:
    """Resolve a team skill repo path, applying sync-time overlays if needed."""
    repo = link.resolve()
    if link.name == CDE_RANKING_SKILLS:
        return _prepare_cde_ranking_skills_for_sync(project_root, repo)
    return repo


def _iter_skill_dirs(root: Path) -> Iterator[Path]:
    """root 하위에서 SKILL.md를 가진 스킬 디렉토리를 카테고리 깊이 무관하게 찾는다.

    스킬 디렉토리(SKILL.md 보유)를 찾으면 그 내부(references/ 등)로는 더 내려가지 않아
    스킬 내부의 부수 SKILL.md를 중복 수집하지 않는다.
    """
    if not root.is_dir():
        return
    for child in sorted(root.iterdir()):
        if not child.is_dir() or child.name.startswith((".", "_")):
            continue
        if (child / "SKILL.md").is_file():
            yield child  # 스킬 루트 — 내부로 재귀하지 않음
        else:
            yield from _iter_skill_dirs(child)  # 카테고리 디렉토리 — 한 단계 더


def _collect_skill_sources(
    project_root: Path,
    skills_include: list[str] | None = None,
    skills_exclude: list[str] | None = None,
    prepare_team_rebase: bool = True,
) -> list[Path]:
    """스킬 소스 디렉토리 수집 (개인 harness + always-team + optional team)

    수집 순서 (일반 충돌은 개인 우선, 활성 팀 정본은 개인 사본을 교체):
      1) 개인:   ai-env/megan-harness/skills/**/<skill>/  (카테고리 무관 재귀)
      2) always: ALWAYS_TEAM_SKILLS — skills_exclude 로만 제외
      3) team:   skills_include / skills_exclude 옵션이 있을 때만 cde-*skills 스캔

    Args:
        project_root: ai-env 프로젝트 루트
        skills_include: 포함할 팀 스킬 디렉토리 이름 (예: ["cde-skills"])
        skills_exclude: 제외할 팀 스킬 디렉토리 이름.
            ALWAYS_TEAM_SKILLS 도 이 목록에 있으면 제외된다.
        prepare_team_rebase: True면 cde-ranking 작업 브랜치용 rebase worktree를 준비한다.

    Returns:
        스킬 서브디렉토리 경로 리스트 (스킬 이름 기준 dedup, 활성 팀 정본 우선)
    """
    sources: list[Path] = []
    seen: set[str] = set()

    def _add(skill: Path) -> None:
        # 스킬 이름(basename) 기준 first-wins: 먼저 수집된 소스가 이긴다.
        # 활성 팀 레이아웃의 우선순위는 _scan_team_link에서 별도로 적용한다.
        if skill.name in seen:
            return
        seen.add(skill.name)
        sources.append(skill)

    def _scan_team_link(link: Path) -> None:
        repo = _team_repo_for_sync(project_root, link) if prepare_team_rebase else link.resolve()
        scan_dir = _resolve_team_skill_root(repo)
        for d in sorted(scan_dir.iterdir()):
            if d.is_dir() and not d.name.startswith((".", "_")) and (d / "SKILL.md").exists():
                if _is_canonical_team_skill(d) and d.name in seen:
                    sources[:] = [source for source in sources if source.name != d.name]
                    seen.remove(d.name)
                _add(d)

    # 1) 개인 스킬 — ai-env/megan-harness/skills/ (카테고리 무관 재귀 스캔)
    #    일반 충돌은 개인 우선. 활성 팀 정본은 아래에서 교체한다.
    harness_skills = project_root / "megan-harness" / "skills"
    for skill in _iter_skill_dirs(harness_skills):
        _add(skill)

    # 2) ALWAYS 팀 스킬 (skills_exclude 로만 옵트아웃)
    for always_name in ALWAYS_TEAM_SKILLS:
        if skills_exclude is not None and always_name in skills_exclude:
            continue
        link = project_root / always_name
        if not link.exists():
            continue
        _scan_team_link(link)

    # 통합된 랭킹 별칭의 옛 개인 구현은 활성 스킬로 다시 배포하지 않는다.
    ranking_root = project_root / CDE_RANKING_SKILLS / ".claude" / "skills"
    if ranking_root.is_dir() and CDE_RANKING_SKILLS not in (skills_exclude or []):
        aliases = {
            "spark-optimize": "spark-debug",
            "self-review": "pr-digest",
            "ranking-batch-task-execution": "ranking-develop",
        }
        sources[:] = [
            source
            for source in sources
            if source.name not in aliases
            or not (ranking_root / aliases[source.name] / "SKILL.md").exists()
        ]

    # 옵션이 없으면 개인 + always 만
    if skills_include is None and skills_exclude is None:
        return sources

    # 3) 옵션 지정 시 team 스킬 추가 스캔 (cde-*skills 심링크)
    for item in sorted(project_root.iterdir()):
        if item.name in ALWAYS_TEAM_SKILLS or not _is_team_skill_link(
            item, skills_include, skills_exclude
        ):
            continue
        _scan_team_link(item)

    return sources


def _is_team_skill_link(
    item: Path,
    skills_include: list[str] | None,
    skills_exclude: list[str] | None,
) -> bool:
    """item이 수집 대상 cde-*skills 심링크인지 판정 (include/exclude 필터 포함)."""
    if not (item.name.startswith("cde-") and item.name.endswith("skills")):
        return False
    if not item.exists():  # broken symlink
        return False
    if skills_include is not None and item.name not in skills_include:
        return False
    if skills_exclude is not None and item.name in skills_exclude:
        return False
    return True


def _has_skill_children(container: Path) -> bool:
    """컨테이너 바로 아래에 유효한 SKILL.md 기반 스킬이 있는지 확인."""
    try:
        children = container.iterdir()
    except OSError:
        return False

    return any(
        child.is_dir() and not child.name.startswith((".", "_")) and (child / "SKILL.md").is_file()
        for child in children
    )


def _resolve_team_skill_root(team_repo: Path) -> Path:
    """팀 스킬 레포 내부의 스킬 컨테이너 디렉토리 결정.

    지원 layout (우선순위):
      1) nested: <repo>/.claude/skills/<skill>/SKILL.md
      2) subdir: <repo>/skills/<skill>/SKILL.md
      3) plugin: <repo>/plugins/<plugin-name>/skills/<skill>/SKILL.md
      4) flat:   <repo>/<skill>/SKILL.md
    """
    for candidate in (team_repo / ".claude" / "skills", team_repo / "skills"):
        if candidate.is_dir() and _has_skill_children(candidate):
            return candidate

    plugins_dir = team_repo / "plugins"
    if plugins_dir.is_dir():
        for candidate in sorted(plugins_dir.glob("*/skills")):
            if candidate.is_dir() and _has_skill_children(candidate):
                return candidate

    return team_repo


def _is_canonical_team_skill(skill: Path) -> bool:
    """현재 팀 저장소의 활성 스킬 레이아웃인지 판정한다.

    Returns:
        랭킹 정본 또는 cde-skills 플러그인 원본이면 True.
    """
    root = skill.parent
    return (root.name == "skills" and root.parent.name == ".claude") or (
        root.name == "skills"
        and root.parent.name == "cde-skills"
        and root.parent.parent.name == "plugins"
    )


def _sync_skills_merged(
    project_root: Path,
    dst: Path,
    dry_run: bool,
    skills_include: list[str] | None = None,
    skills_exclude: list[str] | None = None,
    copy_fn: Callable[[Path, Path], None] | None = None,
) -> tuple[str, int]:
    """personal + team 스킬을 합쳐서 동기화하고 stale 스킬을 정리.

    Args:
        project_root: ai-env 프로젝트 루트
        dst: 목적지 디렉토리 (~/.claude/skills, ~/.codex/skills, ~/.agents/skills 등)
        dry_run: True면 실제 복사하지 않음
        skills_include: 포함할 팀 스킬 디렉토리 이름
        skills_exclude: 제외할 팀 스킬 디렉토리 이름
        copy_fn: 스킬 디렉토리 복사 함수 (기본: safe_copy_skill_tree).
            signature: (src: Path, dst: Path) -> None

    Returns:
        (설명, 복사된 스킬 수)

    Notes:
        Codex 0.125+는 SKILL.md 파싱이 엄격해 stale/잘못된 frontmatter가 남으면
        시작 시 경고를 출력한다. 따라서 dst의 현재 소스에 없는 스킬 서브디렉토리는
        제거한다. dotfile/`_`-prefix 디렉토리(`.system` 등)는 보존한다.
        이미 같은 정본을 가리키는 링크는 다시 만들지 않는다.
    """
    if copy_fn is None:
        copy_fn = safe_copy_skill_tree

    skill_dirs = _collect_skill_sources(
        project_root,
        skills_include,
        skills_exclude,
        prepare_team_rebase=not dry_run,
    )

    if not dry_run:
        dst.mkdir(parents=True, exist_ok=True)
        _prune_stale_skills(dst, keep={s.name for s in skill_dirs})
        for skill_dir in skill_dirs:
            target = dst / skill_dir.name
            if _is_canonical_team_skill(skill_dir):
                if target.is_symlink() and target.resolve() == skill_dir.resolve():
                    continue
                if target.is_symlink():
                    target.unlink()
                elif target.exists():
                    shutil.rmtree(target)
                target.symlink_to(skill_dir, target_is_directory=True)
            else:
                copy_fn(skill_dir, target)

    return f"skills/ ({len(skill_dirs)} items)", len(skill_dirs)


def _prune_stale_skills(skills_root: Path, keep: set[str]) -> None:
    """skills_root 하위에서 keep에 없는 스킬 디렉토리를 제거.

    `.system`, `_shared` 같은 dotfile / underscore-prefix 디렉토리는 보존한다
    (해당 에이전트가 자체적으로 관리하는 메타 디렉토리일 수 있음).
    """
    if not skills_root.is_dir():
        return
    for entry in skills_root.iterdir():
        if not entry.is_dir() or entry.name.startswith((".", "_")):
            continue
        if entry.name not in keep:
            if entry.is_symlink():
                entry.unlink()
            else:
                shutil.rmtree(entry, ignore_errors=True)


def _strip_cmux_hooks(settings_json: str) -> str:
    """settings.json에서 cmux 훅 엔트리를 제거

    cmux_notify.sh를 참조하는 훅을 제거하고, 빈 이벤트 카테고리도 정리한다.

    Args:
        settings_json: settings.json 문자열

    Returns:
        cmux 훅이 제거된 settings.json 문자열
    """
    data = json.loads(settings_json)
    hooks = data.get("hooks", {})

    events_to_remove: list[str] = []
    for event_name, matchers in hooks.items():
        if not isinstance(matchers, list):
            continue
        for matcher_block in matchers:
            hook_list = matcher_block.get("hooks", [])
            # cmux 훅 제거
            matcher_block["hooks"] = [
                h for h in hook_list if _CMUX_HOOK_SCRIPT not in h.get("command", "")
            ]
        # 훅이 모두 제거된 matcher 블록 제거
        hooks[event_name] = [m for m in matchers if m.get("hooks")]
        if not hooks[event_name]:
            events_to_remove.append(event_name)

    for event_name in events_to_remove:
        del hooks[event_name]

    return json.dumps(data, indent=2, ensure_ascii=False) + "\n"


def _render_settings_template(template: Path, *, cmux_enabled: bool) -> str:
    """Render a Claude Code settings template with secrets and hook policy."""
    sm = get_secrets_manager()
    content = sm.substitute(template.read_text())

    preferences = load_preferences("claude", get_project_root())
    if preferences:
        data = json.loads(content)
        data.update(preferences)
        content = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    if not cmux_enabled:
        content = _strip_cmux_hooks(content)

    return content


def _write_settings_json(path: Path, content: str) -> None:
    """Write rendered Claude Code settings JSON."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content)


def _sync_claude_user_mcp_servers(claude_json_path: Path, *, dry_run: bool) -> int | None:
    """MCP 서버 정의를 ~/.claude.json top-level mcpServers 에 머지 기록.

    Claude Code 는 settings.json 의 mcpServers 키를 읽지 않는다. MCP 정의는
    ~/.claude.json(user/local scope) 또는 .mcp.json(project scope)에서만
    로드되므로, ai-env 가 관리하는 서버 dict 를 user scope 에 기록한다.
    기존 파일의 다른 키(projects 등)는 보존하고 mcpServers 키만 갱신한다.

    Args:
        claude_json_path: ~/.claude.json 경로
        dry_run: True 면 파일을 쓰지 않고 서버 수만 반환

    Returns:
        기록한 MCP 서버 수. 생성 대상이 없으면 None.
    """
    # 순환 import 방지를 위해 함수 내부에서 generator import
    from ..mcp.generator import MCPConfigGenerator

    secrets = get_secrets_manager()
    generator = MCPConfigGenerator(secrets)
    servers = generator.generate_claude_user_mcp_servers()
    if not servers:
        return None

    if not dry_run:
        if claude_json_path.exists():
            data = json.loads(claude_json_path.read_text())
        else:
            data = {}
        data["mcpServers"] = servers
        claude_json_path.parent.mkdir(parents=True, exist_ok=True)
        claude_json_path.write_text(json.dumps(data, indent=2))

    return len(servers)


def _ensure_symlink(
    target: Path,
    link: Path,
    *,
    dry_run: bool = False,
    allow_missing_target: bool = False,
) -> bool:
    """Ensure ``link`` is a symlink pointing at ``target``.

    Used to share common Claude assets (CLAUDE.md, commands, skills, ...) into
    the personal config directory without duplicating them. The ``CLAUDE_CONFIG_DIR``
    personal profile replaces the whole user-level config dir, so assets not present
    there would be invisible — symlinks reuse the canonical ``~/.claude`` copies.

    Args:
        target: Path the symlink should point to.
        link: Symlink path to create or repair.
        dry_run: If True, do not touch the filesystem.
        allow_missing_target: If True, create the link even when ``target`` does not
            yet exist. Use for managed paths written later in the same sync run
            (e.g. ``~/.codex/config.toml`` produced by the MCP generator step) — the
            dangling symlink resolves once the target is created.

    Returns:
        True if the link already pointed at ``target`` (or would after creation),
        False if ``target`` is missing (and ``allow_missing_target`` is False) so
        nothing was linked.
    """
    if not target.exists() and not allow_missing_target:
        return False

    if dry_run:
        return True

    # 이미 올바른 심링크면 그대로 둔다.
    if link.is_symlink():
        try:
            # 타깃이 아직 없을 수 있으므로 strict=False로 비교한다.
            if link.resolve(strict=False) == target.resolve(strict=False):
                return True
        except OSError:
            pass  # 깨진 심링크 → 아래에서 교체
        link.unlink()
    elif link.exists():
        # 심링크가 아닌 실제 파일/디렉토리가 있으면 건드리지 않고 건너뛴다.
        return False

    link.parent.mkdir(parents=True, exist_ok=True)
    link.symlink_to(target, target_is_directory=target.is_dir())
    return True


def _sync_codex_rules(project_root: Path, agent_root: Path, dry_run: bool) -> dict[str, str]:
    """Claude rules를 ``<agent_root>/rules``에 미러하고 Codex 실행 정책을 배포한다.

    미러는 rules 폴더를 통째로 교체하므로, 사용자가 둔 ``*.rules``는 미러 전에 보관했다가 되돌린다.
    ai-env 관리 정책(``.codex/rules/*.rules``)은 그 뒤에 덮어쓴다.
    """
    target = agent_root / "rules"
    kept = {p.name: p.read_bytes() for p in target.glob("*.rules")} if target.is_dir() else {}
    results: dict[str, str] = {}
    desc, _ = _sync_file_or_dir(project_root / ".claude" / "rules", target, dry_run)
    if desc:
        results[desc] = str(target)
    policy_files = sorted((project_root / ".codex" / "rules").glob("*.rules"))
    if not dry_run:
        if kept or policy_files:
            target.mkdir(parents=True, exist_ok=True)
        for name, data in kept.items():
            (target / name).write_bytes(data)
        for policy_file in policy_files:
            shutil.copy2(policy_file, target / policy_file.name)
    if policy_files:
        results[f"codex exec policy ({len(policy_files)} files)"] = str(target)
    return results


def _codex_hook(command: str, timeout: int | None = None) -> dict[str, str | int]:
    """Codex hooks.json command hook entry."""
    hook: dict[str, str | int] = {"type": "command", "command": command}
    if timeout is not None:
        hook["timeout"] = timeout
    return hook


def _codex_matcher(*commands: str | dict[str, str | int], matcher: str = "") -> dict[str, Any]:
    """Codex hooks.json matcher block. 문자열은 timeout 없는 command hook이다."""
    block: dict[str, Any] = {
        "hooks": [_codex_hook(c) if isinstance(c, str) else c for c in commands]
    }
    if matcher:
        block["matcher"] = matcher
    return block


def _codex_hooks_json(hooks_dir: Path, *, cmux_enabled: bool) -> str:
    """Codex hooks.json을 생성하며 동기 SessionEnd의 3초 상한을 지킨다."""
    session_start = f"bash '{hooks_dir / 'session_start.sh'}'"
    session_end = f"bash '{hooks_dir / 'session_end.sh'}'"
    pre_compact = f"bash '{hooks_dir / 'pre_compact.sh'}'"
    security_guard = f"bash '{hooks_dir / 'security_guard.sh'}'"
    event_log = f"bash '{hooks_dir / 'hook_event_log.sh'}'"
    cmux = f"bash '{hooks_dir / _CMUX_HOOK_SCRIPT}'"
    journal_command = f"bash '{hooks_dir / 'session_journal.sh'}' codex"
    journal = _codex_hook(journal_command, JOURNAL_HOOK_TIMEOUT_SECONDS)

    notify_hooks = [event_log]
    if cmux_enabled:
        notify_hooks.append(cmux)

    session_end_hooks = [
        _codex_hook(command, CODEX_SESSION_END_TIMEOUT_SECONDS)
        for command in (session_end, *notify_hooks, journal_command)
    ]

    data = {
        "hooks": {
            "SessionStart": [
                _codex_matcher(session_start, *notify_hooks, journal, matcher="startup|resume")
            ],
            "UserPromptSubmit": [_codex_matcher(*notify_hooks, journal)],
            "PreToolUse": [
                _codex_matcher(
                    security_guard,
                    matcher="Bash|shell|shell_command|exec_command|unified_exec|local_shell|user_shell",
                ),
                _codex_matcher(event_log),
            ],
            "PostToolUse": [_codex_matcher(*notify_hooks)],
            "PreCompact": [_codex_matcher(pre_compact, *notify_hooks)],
            "SessionEnd": [_codex_matcher(*session_end_hooks)],
            "Stop": [_codex_matcher(*notify_hooks, journal)],
            "TaskCompleted": [_codex_matcher(*notify_hooks)],
            "Notification": [_codex_matcher(*notify_hooks)],
        }
    }
    return json.dumps(data, indent=2, ensure_ascii=False) + "\n"


def _sync_codex_hooks(
    project_root: Path,
    agent_root: Path,
    dry_run: bool,
    *,
    cmux_enabled: bool,
) -> dict[str, str]:
    """Sync Claude-compatible hook scripts and Codex hooks.json."""
    source_hooks = project_root / ".claude" / "hooks"
    extra_hooks = project_root / ".codex" / "hooks"
    target_hooks = agent_root / "hooks"
    results: dict[str, str] = {}

    if source_hooks.is_dir():
        desc, count = _sync_hooks(source_hooks, target_hooks, dry_run, cmux_enabled=cmux_enabled)
        if count:
            results[desc] = str(target_hooks)

    if extra_hooks.is_dir():
        hook_files = sorted(extra_hooks.glob("*.sh"))
        if not dry_run:
            target_hooks.mkdir(parents=True, exist_ok=True)
            for hook_file in hook_files:
                target = target_hooks / hook_file.name
                shutil.copy2(hook_file, target)
                target.chmod(target.stat().st_mode | 0o755)
        if hook_files:
            results[f"codex hooks/ ({len(hook_files)} scripts)"] = str(target_hooks)

    hooks_json = agent_root / "hooks.json"
    if not dry_run:
        hooks_json.parent.mkdir(parents=True, exist_ok=True)
        hooks_json.write_text(
            _codex_hooks_json(target_hooks, cmux_enabled=cmux_enabled),
            encoding="utf-8",
        )
    results["hooks.json"] = str(hooks_json)
    return results


def sync_claude_global_config(
    dry_run: bool = False,
    skills_include: list[str] | None = None,
    skills_exclude: list[str] | None = None,
) -> dict[str, str]:
    """
    글로벌 Claude Code 설정 동기화
    ai-env/.claude → ~/.claude
    (CLAUDE.md, commands/, rules/, skills/, settings.json, hooks/)

    cmux_enabled 설정에 따라 cmux 훅을 조건부로 포함/제외한다.
    skills는 ai-env/megan-harness/skills/ (personal)를 동기화한다.
    team 스킬(cde-*skills)은 옵션으로 지정했을 때만 함께 동기화한다.

    Args:
        dry_run: True면 실제 복사하지 않음
        skills_include: 포함할 팀 스킬 디렉토리 이름 (예: ["cde-skills"])
        skills_exclude: 제외할 팀 스킬 디렉토리 이름 (예: ["cde-ranking-skills"])
    """
    project_root = get_project_root()
    source_dir = project_root / ".claude"
    global_dir = source_dir / "global"  # CLAUDE.md와 settings.json.template 위치
    target_dir = Path.home() / ".claude"

    # settings.yaml에서 cmux 활성화 여부 확인
    settings = load_settings()
    cmux_enabled = settings.cmux_enabled

    results: dict[str, str] = {}

    if not source_dir.exists():
        return results

    # 1. CLAUDE.md 동기화 (global/에서)
    desc, _ = _sync_file_or_dir(global_dir / "CLAUDE.md", target_dir / "CLAUDE.md", dry_run)
    if desc:
        results[desc] = str(target_dir / "CLAUDE.md")

    # 2. settings.json 생성 (환경변수 치환 + cmux 조건부 처리, global/에서)
    settings_template = global_dir / "settings.json.template"
    settings_dst = target_dir / "settings.json"
    if settings_template.exists():
        content = _render_settings_template(settings_template, cmux_enabled=cmux_enabled)

        if not dry_run:
            _write_settings_json(settings_dst, content)
        results["settings.json"] = str(settings_dst)

        # legacy enterprise 프로필 파일도 같은 내용으로 생성한다. Bedrock 전용 설정은
        # 더 이상 포함하지 않으며, 기존 스크립트/문서 호환성을 위해 파일명만 유지한다.
        enterprise_dst = target_dir / "settings.enterprise.json"
        if not dry_run:
            _write_settings_json(enterprise_dst, content)
        results["settings.enterprise.json"] = str(enterprise_dst)

    # 2b. MCP 서버 정의를 ~/.claude.json top-level mcpServers 에 기록.
    #     (settings.json 의 mcpServers 는 Claude Code 가 읽지 않으므로 user scope 에 둔다.)
    claude_json_path = Path.home() / ".claude.json"
    server_count = _sync_claude_user_mcp_servers(claude_json_path, dry_run=dry_run)
    if server_count is not None:
        results[f"~/.claude.json mcpServers ({server_count} servers)"] = str(claude_json_path)

    # personal 프로필은 별도 config 디렉토리(~/.claude-personal)로 분리한다.
    # `claude personal`은 CLAUDE_CONFIG_DIR로 이 디렉토리를 user-level 설정으로 쓴다.
    # (공용 자산 심링크는 모든 자산을 ~/.claude에 동기화한 뒤 함수 끝에서 건다.)
    personal_settings_template = global_dir / "settings.personal.json.template"
    if personal_settings_template.exists():
        personal_dir = Path.home() / ".claude-personal"
        personal_settings_dst = personal_dir / "settings.json"
        personal_content = _render_settings_template(
            personal_settings_template,
            cmux_enabled=cmux_enabled,
        )
        if not dry_run:
            _write_settings_json(personal_settings_dst, personal_content)
        results["settings.personal.json"] = str(personal_settings_dst)

    # 3. commands/ 동기화 (.claude/commands → ~/.claude/commands)
    desc, _ = _sync_file_or_dir(source_dir / "commands", target_dir / "commands", dry_run)
    if desc:
        results[desc] = str(target_dir / "commands")

    # 4. rules/ 동기화 (.claude/rules → ~/.claude/rules). guides/는 자동 로드 폴더 밖에 두고
    #    글로벌 CLAUDE.md 안내에 따라 필요한 작업에서만 읽는다.
    for asset in ("rules", "guides"):
        desc, _ = _sync_file_or_dir(source_dir / asset, target_dir / asset, dry_run)
        if desc:
            results[desc] = str(target_dir / asset)

    # 5. agents/ 동기화 (.claude/agents + megan-harness/agents → ~/.claude/agents)
    agent_count = _sync_agents_merged(project_root, target_dir / "agents", dry_run)
    if agent_count:
        results[f"agents/ ({agent_count} files)"] = str(target_dir / "agents")

    # 6. hooks/ 동기화 (.claude/hooks → ~/.claude/hooks, cmux 조건부)
    desc, _ = _sync_file_or_dir(
        source_dir / "hooks", target_dir / "hooks", dry_run, cmux_enabled=cmux_enabled
    )
    if desc:
        results[desc] = str(target_dir / "hooks")

    # 7. skills/ 동기화 (personal + team 합쳐서 → ~/.claude/skills)
    desc, _ = _sync_skills_merged(
        project_root, target_dir / "skills", dry_run, skills_include, skills_exclude
    )
    if desc:
        results[desc] = str(target_dir / "skills")

    # 공용 자산을 personal config 디렉토리에 심링크로 재사용한다.
    # (settings.json은 위에서 personal 전용 내용으로 이미 기록함)
    if (global_dir / "settings.personal.json.template").exists():
        personal_dir = Path.home() / ".claude-personal"
        for asset in ("CLAUDE.md", "commands", "rules", "guides", "skills", "agents", "hooks"):
            if _ensure_symlink(target_dir / asset, personal_dir / asset, dry_run=dry_run):
                results[f"personal:{asset}"] = str(personal_dir / asset)

    return results


def _copy_commands_tree(src: Path, dst: Path, dry_run: bool) -> int:
    """commands/ 트리에서 .md 파일만 보존 복사 (서브디렉토리 포함).

    Codex는 슬래시 커맨드를 직접 실행하지 않지만, 워크플로우 정의 MD를
    참조 자료로 활용할 수 있다.

    Returns:
        복사된 .md 파일 수
    """
    if not dry_run and dst.exists():
        shutil.rmtree(dst)

    count = 0
    md_files = sorted(src.rglob("*.md"))
    for md_file in md_files:
        rel = md_file.relative_to(src)
        target_path = dst / rel
        if not dry_run:
            target_path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(md_file, target_path)
        count += 1
    return count


def _collect_agent_sources(project_root: Path) -> list[Path]:
    """에이전트 정의(.md) 파일 수집 (.claude/agents + megan-harness/agents).

    수집 순서 (파일 stem 충돌 시 먼저 수집된 것이 이김):
      1) legacy: ai-env/.claude/agents/*.md
      2) 개인:   ai-env/megan-harness/agents/**/*.md (카테고리 하위 디렉토리 허용)

    dot/underscore 로 시작하는 파일·디렉토리는 제외한다.

    Args:
        project_root: ai-env 프로젝트 루트

    Returns:
        에이전트 .md 파일 경로 리스트 (stem 기준 dedup)
    """
    sources: list[Path] = []
    seen: set[str] = set()
    bases = (
        project_root / ".claude" / "agents",
        project_root / "megan-harness" / "agents",
    )
    for base in bases:
        if not base.is_dir():
            continue
        for md_file in sorted(base.rglob("*.md")):
            rel_parts = md_file.relative_to(base).parts
            if any(part.startswith((".", "_")) for part in rel_parts):
                continue
            if md_file.stem in seen:
                continue
            seen.add(md_file.stem)
            sources.append(md_file)
    return sources


def _sync_agents_merged(project_root: Path, dst: Path, dry_run: bool) -> int:
    """수집된 에이전트 정의를 dst에 평탄화 복사.

    수집 결과가 비어 있으면 dst를 건드리지 않는다 (소스 디렉토리가
    없을 때 기존 배포본을 지우지 않기 위함).

    Args:
        project_root: ai-env 프로젝트 루트
        dst: 목적지 디렉토리 (~/.claude/agents, ~/.codex/agents 등)
        dry_run: True면 실제 복사하지 않음

    Returns:
        복사된 에이전트 .md 파일 수
    """
    agent_files = _collect_agent_sources(project_root)
    if not agent_files:
        return 0
    if not dry_run:
        if dst.exists():
            shutil.rmtree(dst)
        dst.mkdir(parents=True, exist_ok=True)
        for md_file in agent_files:
            shutil.copy2(md_file, dst / md_file.name)
    return len(agent_files)


def sync_agent_instructions(dry_run: bool = False) -> dict[str, str]:
    """지침·rules·guides만 두 에이전트에 배포한다.

    팀 저장소·스킬·인증·런타임 설정은 읽거나 변경하지 않는다.
    personal 프로필은 같은 지침을 링크로 재사용한다.
    """
    project_root = get_project_root()
    source = project_root / ".claude" / "global" / "CLAUDE.md"
    if not source.is_file():
        return {}
    content = source.read_text(encoding="utf-8")
    rules = project_root / ".claude" / "rules"
    index = _build_rules_index(rules)
    results: dict[str, str] = {}
    for folder, filename in ((".claude", "CLAUDE.md"), (".codex", "AGENTS.md")):
        root = Path.home() / folder
        target = root / filename
        rendered = content
        if folder == ".codex" and index:
            rendered = content.rstrip() + "\n" + index
        if not dry_run:
            root.mkdir(parents=True, exist_ok=True)
            target.write_text(rendered, encoding="utf-8")
        results[f"{folder}/{filename}"] = str(target)
        if folder == ".codex":
            results.update(_sync_codex_rules(project_root, root, dry_run))
            assets: tuple[str, ...] = ("guides",)
        else:
            assets = ("rules", "guides")
        for asset in assets:
            desc, _ = _sync_file_or_dir(project_root / ".claude" / asset, root / asset, dry_run)
            if desc:
                results[f"{folder}/{asset}"] = str(root / asset)
        for asset in (filename, "rules", "guides"):
            personal = Path.home() / f"{folder}-personal" / asset
            _ensure_symlink(root / asset, personal, dry_run=dry_run)
    return results


def sync_codex_global_config(
    dry_run: bool = False,
    skills_include: list[str] | None = None,
    skills_exclude: list[str] | None = None,
) -> dict[str, str]:
    """Codex CLI 글로벌 설정 동기화.

    출력:
    - ~/.codex/AGENTS.md          ← .claude/global/CLAUDE.md + 스킬 인덱스
    - ~/.codex/rules/             ← .claude/rules + AGENTS.md 로딩 인덱스, .codex/rules/*.rules 실행 정책
    - ~/.codex/skills/            ← megan-harness/skills + team skills (Codex YAML로 정규화)
    - ~/.agents/skills/           ← 동일 (Codex 0.125+ 통합 스킬 위치)
    - ~/.codex/commands/          ← .claude/commands/ MD 트리 (참조)
    - ~/.codex/project-profile.yaml ← .claude/project-profile.yaml
    """
    project_root = get_project_root()
    source = project_root / ".claude" / "global" / "CLAUDE.md"

    if not source.exists():
        return {}

    # 1) AGENTS.md = CLAUDE.md + 규칙 인덱스. 스킬 목록은 Codex가 ~/.agents/skills에서
    #    자체 예산으로 읽으므로 중복해서 넣지 않는다.
    content = source.read_text(encoding="utf-8")
    rules_source = project_root / ".claude" / "rules"
    rules_index = _build_rules_index(rules_source)
    if rules_index:
        content = content.rstrip() + "\n" + rules_index

    agent_root = Path.home() / ".codex"
    agents_md = agent_root / "AGENTS.md"
    if not dry_run:
        agents_md.parent.mkdir(parents=True, exist_ok=True)
        agents_md.write_text(content, encoding="utf-8")

    results: dict[str, str] = {"AGENTS.md": str(agents_md)}

    settings = load_settings()
    results.update(
        _sync_codex_hooks(project_root, agent_root, dry_run, cmux_enabled=settings.cmux_enabled)
    )

    # 2) rules/ — Claude rules를 참조 자료로 미러하고 AGENTS.md 인덱스로 조건부 로딩
    results.update(_sync_codex_rules(project_root, agent_root, dry_run))
    # 필요할 때만 읽는 지침. 글로벌 지침의 안내에 따라 해당 작업에서 읽는다.
    desc, _ = _sync_file_or_dir(project_root / ".claude" / "guides", agent_root / "guides", dry_run)
    if desc:
        results[desc] = str(agent_root / "guides")

    # 3) skills/ — Codex 호환 frontmatter로 정규화하여 ~/.codex/skills 와
    #    ~/.agents/skills (Codex 0.125+ 통합 위치) 두 곳에 복사
    for skills_dir in (agent_root / "skills", Path.home() / ".agents" / "skills"):
        desc, count = _sync_skills_merged(
            project_root,
            skills_dir,
            dry_run,
            skills_include,
            skills_exclude,
            copy_fn=copy_skill_tree_for_codex,
        )
        if count:
            results[f"{desc} → {skills_dir}"] = str(skills_dir)

    # 4) commands/ — Claude 슬래시 커맨드 정의 트리를 참조 자료로 미러
    src_commands = project_root / ".claude" / "commands"
    if src_commands.is_dir():
        dst_commands = agent_root / "commands"
        md_count = _copy_commands_tree(src_commands, dst_commands, dry_run)
        if md_count:
            results[f"commands/ ({md_count} files)"] = str(dst_commands)

    # 5) agents/ — Claude agent definitions as shared reference material
    dst_agents = agent_root / "agents"
    agent_count = _sync_agents_merged(project_root, dst_agents, dry_run)
    if agent_count:
        results[f"agents/ ({agent_count} files)"] = str(dst_agents)

    # 6) project-profile.yaml — 그대로 복사
    src_profile = project_root / ".claude" / "project-profile.yaml"
    if src_profile.is_file():
        dst_profile = agent_root / "project-profile.yaml"
        if not dry_run:
            dst_profile.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src_profile, dst_profile)
        results["project-profile.yaml"] = str(dst_profile)

    # 7) personal 프로필 미러 (~/.codex-personal)
    # `codex personal`은 CODEX_HOME=~/.codex-personal로 별도 auth.json(개인 계정)만
    # 분리하고, 공용 자산(AGENTS.md/skills/commands/agents/config.toml 등)은 ~/.codex를
    # 심링크로 재사용한다. auth.json은 절대 심링크하지 않아 계정이 섞이지 않게 한다.
    #
    # config.toml은 이 함수가 아니라 이후 단계(MCP generator의 save_all)에서 생성되므로,
    # 첫 sync 시점엔 아직 없을 수 있다. allow_missing_target로 dangling 심링크를 먼저 만들어
    # 두면 generator가 config.toml을 쓰는 순간 자동으로 해석되어 첫 sync에서도 동작한다.
    personal_root = Path.home() / ".codex-personal"
    # 같은 sync 실행 안에서 나중에 생성되는 managed 경로 (generator가 기록)
    generated_later = {"config.toml"}
    for asset in (
        "AGENTS.md",
        "rules",
        "guides",
        "skills",
        "commands",
        "agents",
        "project-profile.yaml",
        "config.toml",
        "hooks",
        "hooks.json",
    ):
        if _ensure_symlink(
            agent_root / asset,
            personal_root / asset,
            dry_run=dry_run,
            allow_missing_target=asset in generated_later,
        ):
            results[f"codex-personal:{asset}"] = str(personal_root / asset)

    return results
