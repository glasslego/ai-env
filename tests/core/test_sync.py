"""Tests for sync logic."""

import json
import stat
import subprocess
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from ai_env.core.sync import (
    _collect_agent_sources,
    _collect_skill_sources,
    _sync_file_or_dir,
    _sync_skills_merged,
    safe_copy_skill_tree,
    sync_claude_global_config,
    sync_codex_global_config,
)


@pytest.fixture()
def mock_secrets_manager():
    """Mock secrets manager."""
    with patch("ai_env.core.sync.get_secrets_manager") as mock:
        manager = MagicMock()
        manager.list.return_value = {"API_KEY": "test_key"}
        manager.substitute.side_effect = lambda s: s.replace("${API_KEY}", "test_key")
        # 미설정 키는 빈 문자열로 — url 기반(sse/http) 서버는 url 없으면 스킵된다.
        manager.get.return_value = ""
        mock.return_value = manager
        yield mock


def test_sync_file_copy(tmp_path):
    """Test single file copy."""
    src = tmp_path / "source.txt"
    src.write_text("content")
    dst = tmp_path / "dest.txt"

    desc, count = _sync_file_or_dir(src, dst)

    assert count == 1
    assert dst.read_text() == "content"


def test_sync_directory_copy(tmp_path):
    """Test directory recursive copy."""
    src = tmp_path / "source"
    src.mkdir()
    (src / "file1.txt").write_text("1")
    (src / "subdir").mkdir()
    (src / "subdir" / "file2.txt").write_text("2")

    dst = tmp_path / "target"

    desc, count = _sync_file_or_dir(src, dst)

    assert count == 1  # 1 directory item
    assert (dst / "file1.txt").exists()
    assert (dst / "subdir" / "file2.txt").exists()


def test_sync_claude_global_config(tmp_path, mock_secrets_manager):
    """Test global config sync."""
    # Setup source structure
    project_root = tmp_path / "ai-env"
    source_dir = project_root / ".claude"
    global_dir = source_dir / "global"
    global_dir.mkdir(parents=True)

    (global_dir / "CLAUDE.md").write_text("# Claude Global")
    (global_dir / "settings.json.template").write_text('{"key": "${API_KEY}"}')

    target_dir = tmp_path / "home" / ".claude"

    with (
        patch("ai_env.core.sync.get_project_root", return_value=project_root),
        patch("pathlib.Path.home", return_value=tmp_path / "home"),
    ):
        results = sync_claude_global_config()

        assert "settings.json" in results

        # Verify substitution
        settings_dst = target_dir / "settings.json"
        assert settings_dst.exists()
        assert '{"key": "test_key"}' in settings_dst.read_text()


def test_sync_writes_mcp_servers_to_claude_json_preserving_keys(tmp_path, mock_secrets_manager):
    """MCP 서버는 settings.json 이 아니라 ~/.claude.json top-level mcpServers 에 기록되고,
    기존 ~/.claude.json 의 다른 키(projects 등)는 보존되어야 한다."""
    project_root = tmp_path / "ai-env"
    global_dir = project_root / ".claude" / "global"
    global_dir.mkdir(parents=True)
    (global_dir / "CLAUDE.md").write_text("# Claude Global")
    (global_dir / "settings.json.template").write_text('{"key": "${API_KEY}"}')

    home_dir = tmp_path / "home"
    home_dir.mkdir()
    claude_json = home_dir / ".claude.json"
    # 기존 ~/.claude.json — projects 키는 보존되어야 한다.
    claude_json.write_text(json.dumps({"projects": {"/some/path": {"trust": True}}}))

    with (
        patch("ai_env.core.sync.get_project_root", return_value=project_root),
        patch("pathlib.Path.home", return_value=home_dir),
    ):
        results = sync_claude_global_config()

    data = json.loads(claude_json.read_text())
    # 기존 키 보존
    assert data["projects"] == {"/some/path": {"trust": True}}
    # MCP 서버가 top-level mcpServers 에 기록됨 (실제 mcp_servers.yaml 기반, stdio 서버 다수)
    assert "mcpServers" in data
    assert data["mcpServers"], "mcpServers should be non-empty"
    # settings.json 에는 mcpServers 가 없어야 한다.
    settings = json.loads((home_dir / ".claude" / "settings.json").read_text())
    assert "mcpServers" not in settings
    # 결과 dict 에 ~/.claude.json 항목이 보고됨
    assert any("claude.json mcpServers" in key for key in results)


def test_sync_claude_global_config_writes_profile_settings(tmp_path, mock_secrets_manager):
    """Claude 설정 동기화 시 enterprise/personal 프로필 파일도 생성."""
    project_root = tmp_path / "ai-env"
    source_dir = project_root / ".claude"
    global_dir = source_dir / "global"
    global_dir.mkdir(parents=True)

    (global_dir / "CLAUDE.md").write_text("# Claude Global")
    (global_dir / "settings.json.template").write_text(
        '{"model": "enterprise", "key": "${API_KEY}"}'
    )
    (global_dir / "settings.personal.json.template").write_text(
        '{"model": "personal", "key": "${API_KEY}"}'
    )

    home_dir = tmp_path / "home"
    target_dir = home_dir / ".claude"
    personal_dir = home_dir / ".claude-personal"

    with (
        patch("ai_env.core.sync.get_project_root", return_value=project_root),
        patch("pathlib.Path.home", return_value=home_dir),
    ):
        results = sync_claude_global_config()

    assert "settings.json" in results
    assert "settings.enterprise.json" in results
    assert "settings.personal.json" in results
    assert json.loads((target_dir / "settings.json").read_text()) == {
        "model": "enterprise",
        "key": "test_key",
    }
    assert json.loads((target_dir / "settings.enterprise.json").read_text()) == {
        "model": "enterprise",
        "key": "test_key",
    }
    # personal 프로필은 별도 config 디렉토리(~/.claude-personal)의 settings.json으로 기록된다.
    assert json.loads((personal_dir / "settings.json").read_text()) == {
        "model": "personal",
        "key": "test_key",
    }
    # 평면 ~/.claude/settings.personal.json은 더 이상 생성하지 않는다.
    assert not (target_dir / "settings.personal.json").exists()
    # 공용 자산은 personal 디렉토리에 심링크로 재사용된다.
    claude_md_link = personal_dir / "CLAUDE.md"
    assert claude_md_link.is_symlink()
    assert claude_md_link.resolve() == (target_dir / "CLAUDE.md").resolve()


def test_sync_claude_global_config_includes_agents(tmp_path, mock_secrets_manager):
    """Claude 동기화 시 .claude/agents markdown 정의도 미러."""
    project_root = tmp_path / "ai-env"
    source_dir = project_root / ".claude"
    global_dir = source_dir / "global"
    global_dir.mkdir(parents=True)
    (global_dir / "CLAUDE.md").write_text("# Claude Global")

    agents_dir = source_dir / "agents"
    agents_dir.mkdir()
    (agents_dir / "router.md").write_text("# router")

    target_dir = tmp_path / "home" / ".claude"

    with (
        patch("ai_env.core.sync.get_project_root", return_value=project_root),
        patch("pathlib.Path.home", return_value=tmp_path / "home"),
    ):
        results = sync_claude_global_config()

    assert any("agents/" in key for key in results), f"missing agents in {results}"
    assert (target_dir / "agents" / "router.md").exists()


def test_sync_claude_global_config_includes_global_rules(tmp_path, mock_secrets_manager):
    """Claude 동기화 시 전역 rules를 team/personal 프로필에 배포한다."""
    project_root = tmp_path / "ai-env"
    source_dir = project_root / ".claude"
    global_dir = source_dir / "global"
    global_dir.mkdir(parents=True)
    (global_dir / "CLAUDE.md").write_text("# Claude Global")
    (global_dir / "settings.personal.json.template").write_text("{}")

    rules_dir = source_dir / "rules"
    rules_dir.mkdir()
    (rules_dir / "python.md").write_text('---\npaths:\n  - "**/*.py"\n---\n\n# Python rules\n')

    home_dir = tmp_path / "home"
    target_dir = home_dir / ".claude"
    personal_dir = home_dir / ".claude-personal"

    with (
        patch("ai_env.core.sync.get_project_root", return_value=project_root),
        patch("pathlib.Path.home", return_value=home_dir),
    ):
        results = sync_claude_global_config()

    assert "rules/" in results
    assert (target_dir / "rules" / "python.md").read_text() == (rules_dir / "python.md").read_text()
    assert (personal_dir / "rules").is_symlink()
    assert (personal_dir / "rules").resolve() == (target_dir / "rules").resolve()


def test_guides_are_deployed_outside_auto_loaded_rules(tmp_path, mock_secrets_manager):
    """필요할 때 읽는 guides/는 rules/와 분리해 배포하고 rule 로딩 인덱스에 넣지 않는다."""
    project_root = tmp_path / "ai-env"
    global_dir = project_root / ".claude" / "global"
    global_dir.mkdir(parents=True)
    (global_dir / "CLAUDE.md").write_text("# Global Instructions")
    (project_root / ".claude" / "rules").mkdir()
    (project_root / ".claude" / "rules" / "journal.md").write_text("# 상시 규칙\n")
    (project_root / ".claude" / "guides").mkdir()
    (project_root / ".claude" / "guides" / "writing.md").write_text("# 작성 지침\n")
    home_dir = tmp_path / "home"

    with (
        patch("ai_env.core.sync.get_project_root", return_value=project_root),
        patch("pathlib.Path.home", return_value=home_dir),
    ):
        sync_codex_global_config()
        sync_claude_global_config()

    for agent_root in (home_dir / ".codex", home_dir / ".claude"):
        assert (agent_root / "guides" / "writing.md").is_file()
        # Claude는 rules/ 아래 파일을 매 세션 자동 로드하므로 guides가 섞이면 안 된다.
        assert not (agent_root / "rules" / "writing.md").exists()
    assert "writing.md" not in (home_dir / ".codex" / "AGENTS.md").read_text()


def test_collect_skill_sources_personal_only(tmp_path):
    """personal skills만 있을 때 수집."""
    project_root = tmp_path / "ai-env"
    skills_dir = project_root / "megan-harness" / "skills"

    # personal skills 생성
    (skills_dir / "git-worktree").mkdir(parents=True)
    (skills_dir / "git-worktree" / "SKILL.md").write_text("# git worktree")
    (skills_dir / "skill-creator").mkdir()
    (skills_dir / "skill-creator" / "SKILL.md").write_text("# creator")

    sources = _collect_skill_sources(project_root)
    names = [s.name for s in sources]

    assert len(sources) == 2
    assert "git-worktree" in names
    assert "skill-creator" in names


def test_collect_skill_sources_from_claude_skills(tmp_path):
    """megan-harness/skills 경로를 personal 소스로 사용."""
    project_root = tmp_path / "ai-env"
    skills_dir = project_root / "megan-harness" / "skills"

    (skills_dir / "my-private-skill").mkdir(parents=True)
    (skills_dir / "my-private-skill" / "SKILL.md").write_text("# personal skill")

    sources = _collect_skill_sources(project_root)
    names = [s.name for s in sources]

    assert len(sources) == 1
    assert "my-private-skill" in names


def test_collect_skill_sources_with_cde_skills(tmp_path):
    """--skills-include 사용 시 team(cde-skills symlink) 포함."""
    project_root = tmp_path / "ai-env"
    skills_dir = project_root / "megan-harness" / "skills"

    # personal skill
    (skills_dir / "git-worktree").mkdir(parents=True)
    (skills_dir / "git-worktree" / "SKILL.md").write_text("# git worktree")

    # cde-skills 실제 디렉토리 (symlink target)
    cde_real = tmp_path / "cde-skills-repo"
    cde_real.mkdir()
    (cde_real / "elasticsearch-query").mkdir()
    (cde_real / "elasticsearch-query" / "SKILL.md").write_text("# ES query")
    (cde_real / "spark-debug").mkdir()
    (cde_real / "spark-debug" / "SKILL.md").write_text("# Spark debug")
    # SKILL.md 없는 디렉토리는 무시
    (cde_real / "scripts").mkdir()
    (cde_real / "scripts" / "some_script.py").write_text("pass")

    # symlink 생성
    cde_link = project_root / "cde-skills"
    cde_link.symlink_to(cde_real)

    sources = _collect_skill_sources(project_root, skills_include=["cde-skills"])
    names = [s.name for s in sources]

    assert len(sources) == 3
    assert "git-worktree" in names
    assert "elasticsearch-query" in names
    assert "spark-debug" in names
    assert "scripts" not in names


def test_collect_skill_sources_with_cde_skills_subdir_layout(tmp_path):
    """skills/ 하위 team repo도 --skills-include로 포함."""
    project_root = tmp_path / "ai-env"
    skills_dir = project_root / "megan-harness" / "skills"

    # personal skill
    (skills_dir / "git-worktree").mkdir(parents=True)
    (skills_dir / "git-worktree" / "SKILL.md").write_text("# git worktree")

    # cde-skills 실제 디렉토리 (repo root/skills/<skill>/SKILL.md)
    cde_real = tmp_path / "cde-skills-repo"
    (cde_real / "skills" / "elasticsearch-query").mkdir(parents=True)
    (cde_real / "skills" / "elasticsearch-query" / "SKILL.md").write_text("# ES query")
    (cde_real / "skills" / "spark-debug").mkdir()
    (cde_real / "skills" / "spark-debug" / "SKILL.md").write_text("# Spark debug")
    # SKILL.md 없는 디렉토리는 무시
    (cde_real / "skills" / "_shared").mkdir()
    (cde_real / "skills" / "_shared" / "README.md").write_text("shared docs")

    # symlink 생성
    (project_root / "cde-skills").symlink_to(cde_real)

    sources = _collect_skill_sources(project_root, skills_include=["cde-skills"])
    names = [s.name for s in sources]

    assert len(sources) == 3
    assert "git-worktree" in names
    assert "elasticsearch-query" in names
    assert "spark-debug" in names
    assert "_shared" not in names


def test_collect_skill_sources_with_cde_skills_plugin_layout(tmp_path):
    """plugins/<name>/skills 레이아웃의 cde-skills 카테고리 스킬을 포함."""
    project_root = tmp_path / "ai-env"
    skills_dir = project_root / "megan-harness" / "skills"

    (skills_dir / "git-worktree").mkdir(parents=True)
    (skills_dir / "git-worktree" / "SKILL.md").write_text("# git worktree")

    cde_real = tmp_path / "cde-skills-repo"
    (cde_real / "skills" / "legacy-trino").mkdir(parents=True)
    (cde_real / "skills" / "legacy-trino" / "_SKILL.md").write_text("# legacy")
    plugin_skills = cde_real / "plugins" / "cde-skills" / "skills"
    (plugin_skills / "data" / "trino").mkdir(parents=True)
    (plugin_skills / "data" / "SKILL.md").write_text("# data")
    (plugin_skills / "data" / "trino" / "_SKILL.md").write_text("# trino")
    (plugin_skills / "orchestration").mkdir()
    (plugin_skills / "orchestration" / "SKILL.md").write_text("# orchestration")
    (plugin_skills / "_shared").mkdir()
    (plugin_skills / "_shared" / "README.md").write_text("shared")

    # repo root의 템플릿 SKILL.md는 실제 team skill 컨테이너가 아니므로 수집되면 안 된다.
    (cde_real / "templates").mkdir(parents=True)
    (cde_real / "templates" / "SKILL.md").write_text("# template")
    (project_root / "cde-skills").symlink_to(cde_real)

    sources = _collect_skill_sources(project_root)
    names = [s.name for s in sources]

    assert "git-worktree" in names
    assert "data" in names
    assert "orchestration" in names
    assert "templates" not in names
    assert "_shared" not in names


def test_sync_skills_merged(tmp_path):
    """--skills-include 사용 시 personal + team 스킬이 합쳐지는지 확인."""
    project_root = tmp_path / "ai-env"
    skills_dir = project_root / "megan-harness" / "skills"

    # personal
    (skills_dir / "mcp-config").mkdir(parents=True)
    (skills_dir / "mcp-config" / "SKILL.md").write_text("# MCP config")

    # team (symlink)
    cde_real = tmp_path / "cde-skills-repo"
    (cde_real / "trino-analyst").mkdir(parents=True)
    (cde_real / "trino-analyst" / "SKILL.md").write_text("# Trino")
    (project_root / "cde-skills").symlink_to(cde_real)

    dst = tmp_path / "target-skills"
    desc, count = _sync_skills_merged(
        project_root, dst, dry_run=False, skills_include=["cde-skills"]
    )

    assert count == 2
    assert (dst / "mcp-config" / "SKILL.md").exists()
    assert (dst / "trino-analyst" / "SKILL.md").exists()


def test_sync_canonical_ranking_overrides_copy_without_changing_source(tmp_path: Path) -> None:
    """개인 사본 대신 정본 링크를 쓰고 재동기화해도 공유 런타임을 보존한다."""
    project = tmp_path / "ai-env"
    personal = project / "megan-harness/skills/ranking/spark-debug"
    personal.mkdir(parents=True)
    (personal / "SKILL.md").write_text("old personal")
    repo = tmp_path / "ranking"
    skill = repo / ".claude/skills/spark-debug"
    skill.mkdir(parents=True)
    (skill / "SKILL.md").write_text("canonical")
    shared = repo / ".claude/skills/_shared"
    shared.mkdir()
    (shared / "runtime.py").write_text("shared runtime")
    (project / "cde-ranking-skills").symlink_to(repo)
    dst = tmp_path / "installed"
    stale = dst / "old-skill"
    dst.mkdir()
    stale.symlink_to(personal)
    link_state: tuple[int, int] | None = None
    for _ in range(2):
        _sync_skills_merged(project, dst, dry_run=False)
        assert (dst / "spark-debug").is_symlink()
        assert (dst / "spark-debug").resolve() == skill
        assert (dst / "spark-debug").resolve().parent.joinpath("_shared/runtime.py").is_file()
        assert (skill / "SKILL.md").read_text() == "canonical"
        assert (personal / "SKILL.md").read_text() == "old personal"
        assert not stale.is_symlink()
        info = (dst / "spark-debug").lstat()
        current_state = (info.st_ino, info.st_mtime_ns)
        if link_state is not None:
            assert current_state == link_state
        link_state = current_state

    # 이미 설치된 링크가 잘못된 원본으로 바뀌어도 정본으로 복구한다.
    installed = dst / "spark-debug"
    installed.unlink()
    installed.symlink_to(personal)
    _sync_skills_merged(project, dst, dry_run=False)
    assert installed.resolve() == skill


def test_sync_plugin_category_overrides_personal_and_preserves_dry_run(tmp_path: Path) -> None:
    """공식 카테고리 스킬은 플러그인 런타임으로 연결하고 dry-run은 쓰지 않는다."""
    project = tmp_path / "ai-env"
    personal = project / "megan-harness/skills/data/data"
    personal.mkdir(parents=True)
    (personal / "SKILL.md").write_text("old")
    repo = tmp_path / "team"
    category = repo / "plugins/cde-skills/skills/data"
    category.mkdir(parents=True)
    (category / "SKILL.md").write_text("current")
    (project / "cde-skills").symlink_to(repo)
    dst = tmp_path / "installed"
    _sync_skills_merged(project, dst, dry_run=True)
    assert not dst.exists()
    _sync_skills_merged(project, dst, dry_run=False)
    assert (dst / "data").is_symlink()
    assert (dst / "data").resolve() == category


def _git(cwd: Path, *args: str) -> None:
    """Run git for sync tests."""
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True)


def _configure_git_user(repo: Path) -> None:
    _git(repo, "config", "user.email", "test@example.com")
    _git(repo, "config", "user.name", "Tester")


def _write_skill(root: Path, name: str, body: str) -> None:
    skill_dir = root / ".claude" / "skills" / name
    skill_dir.mkdir(parents=True, exist_ok=True)
    (skill_dir / "SKILL.md").write_text(body)


def test_collect_cde_ranking_skills_uses_develop_rebased_worktree(tmp_path):
    """cde-ranking 작업 브랜치는 develop 위에 rebase한 skill view를 동기화."""
    project_root = tmp_path / "ai-env"
    project_root.mkdir()
    repo = tmp_path / "cde-ranking-repo"
    repo.mkdir()

    _git(repo, "init", "-q")
    _configure_git_user(repo)

    _write_skill(repo, "base-skill", "# base")
    _git(repo, "add", ".")
    _git(repo, "commit", "-q", "-m", "base")
    _git(repo, "branch", "-M", "develop")

    _git(repo, "checkout", "-q", "-b", "feature-ranking")
    _write_skill(repo, "feature-skill", "# feature")
    _git(repo, "add", ".")
    _git(repo, "commit", "-q", "-m", "feature")

    _git(repo, "checkout", "-q", "develop")
    _write_skill(repo, "develop-skill", "# develop")
    _git(repo, "add", ".")
    _git(repo, "commit", "-q", "-m", "develop update")
    _git(repo, "checkout", "-q", "feature-ranking")

    (project_root / "cde-ranking-skills").symlink_to(repo)

    sources = _collect_skill_sources(project_root)
    names = {source.name for source in sources}
    sync_worktree = project_root / ".claude" / "worktrees" / "cde-ranking-skills-rebased"

    assert {"base-skill", "develop-skill", "feature-skill"} <= names
    assert (
        subprocess.check_output(["git", "branch", "--show-current"], cwd=repo, text=True).strip()
        == "feature-ranking"
    )
    assert any(source.is_relative_to(sync_worktree) for source in sources)

    local_file = sync_worktree / "local-notes.md"
    local_file.write_text("keep")
    with pytest.raises(RuntimeError, match="contains local state"):
        _collect_skill_sources(project_root)
    assert local_file.read_text() == "keep"


def test_collect_cde_ranking_skills_fetches_origin_develop_for_rebase(tmp_path):
    """동기화 전 origin/develop을 fetch해 최신 develop 위의 skill view를 만든다."""
    project_root = tmp_path / "ai-env"
    project_root.mkdir()
    remote = tmp_path / "remote.git"
    upstream = tmp_path / "upstream"
    repo = tmp_path / "cde-ranking-repo"

    _git(tmp_path, "init", "--bare", "-q", str(remote))
    repo.mkdir()
    _git(repo, "init", "-q")
    _configure_git_user(repo)

    _write_skill(repo, "base-skill", "# base")
    _git(repo, "add", ".")
    _git(repo, "commit", "-q", "-m", "base")
    _git(repo, "branch", "-M", "develop")
    _git(repo, "remote", "add", "origin", str(remote))
    _git(repo, "push", "-q", "-u", "origin", "develop")

    _git(repo, "checkout", "-q", "-b", "feature-ranking")
    _write_skill(repo, "feature-skill", "# feature")
    _git(repo, "add", ".")
    _git(repo, "commit", "-q", "-m", "feature")

    _git(tmp_path, "clone", "-q", "--branch", "develop", str(remote), str(upstream))
    _configure_git_user(upstream)
    _write_skill(upstream, "remote-develop-skill", "# remote develop")
    _git(upstream, "add", ".")
    _git(upstream, "commit", "-q", "-m", "remote develop update")
    _git(upstream, "push", "-q", "origin", "develop")

    (project_root / "cde-ranking-skills").symlink_to(repo)

    sources = _collect_skill_sources(project_root)
    names = {source.name for source in sources}

    assert {"base-skill", "feature-skill", "remote-develop-skill"} <= names
    assert (
        subprocess.check_output(["git", "branch", "--show-current"], cwd=repo, text=True).strip()
        == "feature-ranking"
    )


def _setup_multi_team_skills(tmp_path):
    """테스트용 multi-team skills 환경 생성 헬퍼."""
    project_root = tmp_path / "ai-env"
    skills_dir = project_root / "megan-harness" / "skills"

    # personal skill
    (skills_dir / "my-skill").mkdir(parents=True)
    (skills_dir / "my-skill" / "SKILL.md").write_text("# my skill")

    # cde-skills (team 1)
    cde1 = tmp_path / "cde-skills-repo"
    cde1.mkdir()
    (cde1 / "es-query").mkdir()
    (cde1 / "es-query" / "SKILL.md").write_text("# ES query")

    # cde-ranking-skills (team 2)
    cde2 = tmp_path / "cde-ranking-repo"
    cde2.mkdir()
    (cde2 / "ranking-lookup").mkdir()
    (cde2 / "ranking-lookup" / "SKILL.md").write_text("# ranking")
    (cde2 / "score-drilldown").mkdir()
    (cde2 / "score-drilldown" / "SKILL.md").write_text("# score")

    # symlinks
    (project_root / "cde-skills").symlink_to(cde1)
    (project_root / "cde-ranking-skills").symlink_to(cde2)

    return project_root


def test_collect_skills_include(tmp_path):
    """--skills-include로 특정 팀 스킬 추가 + ALWAYS 팀 스킬은 항상 동행.

    팀 레포 layout(flat / subdir) 자체의 처리는
    test_collect_skill_sources_with_cde_skills(_subdir_layout)에서 별도로 검증한다.
    """
    project_root = _setup_multi_team_skills(tmp_path)

    sources = _collect_skill_sources(project_root, skills_include=["cde-skills"])
    names = [s.name for s in sources]

    assert "my-skill" in names  # personal은 항상 포함
    assert "es-query" in names  # cde-skills 포함
    # cde-ranking-skills 는 ALWAYS_TEAM_SKILLS 정책으로 항상 포함
    assert "ranking-lookup" in names
    assert "score-drilldown" in names


def test_collect_skills_exclude(tmp_path):
    """--skills-exclude=cde-ranking-skills 로 ALWAYS 정책을 옵트아웃."""
    project_root = _setup_multi_team_skills(tmp_path)

    sources = _collect_skill_sources(project_root, skills_exclude=["cde-ranking-skills"])
    names = [s.name for s in sources]

    assert "my-skill" in names  # personal은 항상 포함
    assert "es-query" in names  # cde-skills 포함 (filter 모드)
    assert "ranking-lookup" not in names  # 명시적 제외로 ALWAYS 옵트아웃
    assert "score-drilldown" not in names


def test_collect_skills_no_filter(tmp_path):
    """필터 없어도 personal + own + ALWAYS 팀 스킬은 포함."""
    project_root = _setup_multi_team_skills(tmp_path)

    sources = _collect_skill_sources(project_root)
    names = [s.name for s in sources]

    assert "my-skill" in names  # personal
    assert "es-query" in names  # cde-skills (ALWAYS)
    assert "ranking-lookup" in names  # cde-ranking-skills (ALWAYS)
    assert "score-drilldown" in names


def test_collect_skills_personal_overrides_team(tmp_path):
    """이름 충돌 시 개인(megan-harness)이 팀(cde-*)을 이긴다 (name 기준 first-wins)."""
    project_root = tmp_path / "ai-env"
    # 개인: megan-harness/skills/ai-env/spark-debug (개인 버전)
    personal = project_root / "megan-harness" / "skills" / "ai-env" / "spark-debug"
    personal.mkdir(parents=True)
    (personal / "SKILL.md").write_text("# personal spark-debug")
    # 팀: cde-skills/spark-debug (동명 팀 버전)
    cde_real = tmp_path / "cde-skills-repo"
    (cde_real / "spark-debug").mkdir(parents=True)
    (cde_real / "spark-debug" / "SKILL.md").write_text("# team spark-debug")
    (project_root / "cde-skills").symlink_to(cde_real)

    sources = _collect_skill_sources(project_root)
    spark = [s for s in sources if s.name == "spark-debug"]

    assert len(spark) == 1  # 중복 없이 하나만
    assert "megan-harness" in str(spark[0])  # 개인 버전이 이김


def test_collect_skills_recursive_category_scan(tmp_path):
    """megan-harness/skills/{category}/{skill}/ 카테고리 깊이를 재귀 수집하고,
    스킬 내부의 부수 SKILL.md(references/)는 중복 수집하지 않는다."""
    project_root = tmp_path / "ai-env"
    for cat, name in [("ranking", "ranking-lookup"), ("code", "pr-eval"), ("ai-env", "doc-sync")]:
        skill = project_root / "megan-harness" / "skills" / cat / name
        skill.mkdir(parents=True)
        (skill / "SKILL.md").write_text(f"# {name}")
    # 스킬 내부의 부수 SKILL.md는 무시되어야 함
    ref = project_root / "megan-harness" / "skills" / "ranking" / "ranking-lookup" / "references"
    ref.mkdir()
    (ref / "SKILL.md").write_text("# nested — must be ignored")

    sources = _collect_skill_sources(project_root)
    names = sorted(s.name for s in sources)

    assert names == ["doc-sync", "pr-eval", "ranking-lookup"]  # references 제외, 3개만


def test_collect_skills_always_no_double_include(tmp_path):
    """--skills-all 같이 ALWAYS 팀 스킬이 include 에 들어와도 dedup 보장."""
    project_root = _setup_multi_team_skills(tmp_path)

    sources = _collect_skill_sources(
        project_root, skills_include=["cde-skills", "cde-ranking-skills"]
    )
    names = [s.name for s in sources]

    # 중복 없이 한 번씩만
    assert names.count("ranking-lookup") == 1
    assert names.count("score-drilldown") == 1
    assert names.count("es-query") == 1


def test_safe_copy_skill_tree_prunes_large_generated_artifacts(tmp_path):
    """스킬 복사 시 큰 생성 산출물은 제외하고 문서/스크립트는 보존."""
    source = tmp_path / "source-skill"
    target = tmp_path / "target-skill"
    (source / "scripts").mkdir(parents=True)
    (source / "docs").mkdir()
    (source / "SKILL.md").write_text("# skill")
    (source / "scripts" / "helper.py").write_text("print('ok')\n")
    (source / "docs" / "small.html").write_text("<p>small</p>")
    large_artifact = source / "ontology.db"
    with large_artifact.open("wb") as f:
        f.truncate(6 * 1024 * 1024)
    (source / ".pytest_cache").mkdir()
    (source / ".pytest_cache" / "README").write_text("cache")

    safe_copy_skill_tree(source, target)

    assert (target / "SKILL.md").exists()
    assert (target / "scripts" / "helper.py").exists()
    assert (target / "docs" / "small.html").exists()
    assert not (target / "ontology.db").exists()
    assert not (target / ".pytest_cache").exists()


def test_sync_codex_global_config(tmp_path, mock_secrets_manager):
    """Codex 동기화 시 AGENTS.md와 skills/가 생성되는지 확인."""
    project_root = tmp_path / "ai-env"
    global_dir = project_root / ".claude" / "global"
    global_dir.mkdir(parents=True)
    (global_dir / "CLAUDE.md").write_text("# Global Instructions")
    skills_dir = project_root / "megan-harness" / "skills"
    (skills_dir / "spec-manager").mkdir(parents=True)
    (skills_dir / "spec-manager" / "SKILL.md").write_text("# spec")

    target_dir = tmp_path / "home" / ".codex"

    with (
        patch("ai_env.core.sync.get_project_root", return_value=project_root),
        patch("pathlib.Path.home", return_value=tmp_path / "home"),
    ):
        results = sync_codex_global_config()

    assert "AGENTS.md" in results
    assert any("skills/" in key for key in results)
    agents_md = target_dir / "AGENTS.md"
    assert agents_md.exists()
    assert "# Global Instructions" in agents_md.read_text()
    assert (target_dir / "skills" / "spec-manager" / "SKILL.md").exists()


def test_sync_codex_global_config_includes_rules_and_index(tmp_path, mock_secrets_manager):
    """Codex는 전역 rule 파일을 미러하고 AGENTS.md에 로딩 인덱스를 기록한다."""
    project_root = tmp_path / "ai-env"
    global_dir = project_root / ".claude" / "global"
    global_dir.mkdir(parents=True)
    (global_dir / "CLAUDE.md").write_text("# Global Instructions")

    rules_dir = project_root / ".claude" / "rules"
    rules_dir.mkdir()
    (rules_dir / "commit-message.md").write_text("# Commit rules\n")
    (rules_dir / "python.md").write_text('---\npaths:\n  - "**/*.py"\n---\n\n# Python rules\n')

    home_dir = tmp_path / "home"
    target_dir = home_dir / ".codex"
    personal_dir = home_dir / ".codex-personal"

    with (
        patch("ai_env.core.sync.get_project_root", return_value=project_root),
        patch("pathlib.Path.home", return_value=home_dir),
    ):
        results = sync_codex_global_config()

    assert "rules/" in results
    assert (target_dir / "rules" / "commit-message.md").exists()
    assert (target_dir / "rules" / "python.md").exists()

    agents_content = (target_dir / "AGENTS.md").read_text()
    assert "## Global Rule Files" in agents_content
    assert "`~/.codex/rules/commit-message.md` — always" in agents_content
    assert "`~/.codex/rules/python.md` — `**/*.py`" in agents_content

    assert (personal_dir / "rules").is_symlink()
    assert (personal_dir / "rules").resolve() == (target_dir / "rules").resolve()


def test_sync_codex_global_config_dry_run(tmp_path, mock_secrets_manager):
    """Codex dry_run 시 파일 미생성 확인."""
    project_root = tmp_path / "ai-env"
    global_dir = project_root / ".claude" / "global"
    global_dir.mkdir(parents=True)
    (global_dir / "CLAUDE.md").write_text("# Global Instructions")
    skills_dir = project_root / "megan-harness" / "skills"
    (skills_dir / "spec-manager").mkdir(parents=True)
    (skills_dir / "spec-manager" / "SKILL.md").write_text("# spec")

    target_dir = tmp_path / "home" / ".codex"

    with (
        patch("ai_env.core.sync.get_project_root", return_value=project_root),
        patch("pathlib.Path.home", return_value=tmp_path / "home"),
    ):
        results = sync_codex_global_config(dry_run=True)

    assert "AGENTS.md" in results
    assert not (target_dir / "AGENTS.md").exists()
    assert not (target_dir / "skills").exists()


def test_sync_codex_global_config_mirrors_personal_home(tmp_path, mock_secrets_manager):
    """Codex 동기화 시 ~/.codex-personal에 공용 자산 심링크를 만든다.

    `codex personal`(CODEX_HOME=~/.codex-personal)은 별도 auth.json만 분리하고
    AGENTS.md/skills/commands/agents 등 자산은 ~/.codex를 심링크로 재사용한다.
    """
    project_root = tmp_path / "ai-env"
    global_dir = project_root / ".claude" / "global"
    global_dir.mkdir(parents=True)
    (global_dir / "CLAUDE.md").write_text("# Global Instructions")
    skills_dir = project_root / "megan-harness" / "skills"
    (skills_dir / "spec-manager").mkdir(parents=True)
    (skills_dir / "spec-manager" / "SKILL.md").write_text("# spec")

    home_dir = tmp_path / "home"
    codex_dir = home_dir / ".codex"
    personal_dir = home_dir / ".codex-personal"

    with (
        patch("ai_env.core.sync.get_project_root", return_value=project_root),
        patch("pathlib.Path.home", return_value=home_dir),
    ):
        results = sync_codex_global_config()

    # AGENTS.md는 personal 디렉토리에 심링크로 재사용된다.
    agents_link = personal_dir / "AGENTS.md"
    assert agents_link.is_symlink()
    assert agents_link.resolve() == (codex_dir / "AGENTS.md").resolve()
    # skills도 심링크
    skills_link = personal_dir / "skills"
    assert skills_link.is_symlink()
    assert skills_link.resolve() == (codex_dir / "skills").resolve()
    # auth.json은 절대 심링크하지 않는다(계정 분리 보장).
    assert not (personal_dir / "auth.json").exists()
    assert any("codex-personal" in key for key in results)


def test_sync_codex_global_config_config_toml_symlink_survives_first_sync(
    tmp_path, mock_secrets_manager
):
    """config.toml은 generator가 나중에 생성하므로, 첫 sync에서도 dangling 심링크로 만들어 둔다.

    이렇게 하면 같은 sync 실행에서 generator가 ~/.codex/config.toml을 쓰는 순간
    ~/.codex-personal/config.toml 심링크가 자동으로 해석된다(첫 sync 갭 제거).
    """
    project_root = tmp_path / "ai-env"
    global_dir = project_root / ".claude" / "global"
    global_dir.mkdir(parents=True)
    (global_dir / "CLAUDE.md").write_text("# Global Instructions")

    home_dir = tmp_path / "home"
    codex_dir = home_dir / ".codex"
    personal_dir = home_dir / ".codex-personal"

    # 첫 sync: ~/.codex/config.toml이 아직 없는 상태 (generator 미실행)
    with (
        patch("ai_env.core.sync.get_project_root", return_value=project_root),
        patch("pathlib.Path.home", return_value=home_dir),
    ):
        sync_codex_global_config()

    config_link = personal_dir / "config.toml"
    # 타깃이 아직 없어도 심링크 자체는 만들어져야 한다(dangling 허용).
    assert config_link.is_symlink()
    assert config_link.readlink() == (codex_dir / "config.toml")
    # 아직 타깃이 없으므로 해석되지 않는다.
    assert not config_link.exists()

    # generator가 config.toml을 쓰면 동일 심링크가 즉시 해석된다.
    (codex_dir / "config.toml").write_text('model = "gpt-5.5"\n')
    assert config_link.exists()
    assert config_link.read_text() == 'model = "gpt-5.5"\n'

    # 두 번째 sync도 idempotent (심링크 churn 없음)
    with (
        patch("ai_env.core.sync.get_project_root", return_value=project_root),
        patch("pathlib.Path.home", return_value=home_dir),
    ):
        sync_codex_global_config()
    assert config_link.is_symlink()
    assert config_link.read_text() == 'model = "gpt-5.5"\n'


def test_sync_codex_global_config_writes_codex_hooks_json(tmp_path, mock_secrets_manager):
    """Codex 동기화 시 hooks.json과 hook scripts를 생성한다."""
    project_root = tmp_path / "ai-env"
    global_dir = project_root / ".claude" / "global"
    global_dir.mkdir(parents=True)
    (global_dir / "CLAUDE.md").write_text("# Global Instructions")

    hooks_dir = project_root / ".claude" / "hooks"
    hooks_dir.mkdir(parents=True)
    for name in ("session_start.sh", "session_end.sh", "pre_compact.sh", "security_guard.sh"):
        (hooks_dir / name).write_text("#!/usr/bin/env bash\necho hook\n")

    codex_hooks_dir = project_root / ".codex" / "hooks"
    codex_hooks_dir.mkdir(parents=True)
    (codex_hooks_dir / "hook_event_log.sh").write_text("#!/usr/bin/env bash\necho log\n")

    target_dir = tmp_path / "home" / ".codex"

    with (
        patch("ai_env.core.sync.get_project_root", return_value=project_root),
        patch("pathlib.Path.home", return_value=tmp_path / "home"),
    ):
        results = sync_codex_global_config()

    assert "hooks.json" in results
    hooks_json = target_dir / "hooks.json"
    content = hooks_json.read_text()
    assert '"async"' not in content
    assert str(target_dir / "hooks" / "session_end.sh") in content
    assert str(target_dir / "hooks" / "hook_event_log.sh") in content
    assert (target_dir / "hooks" / "session_end.sh").exists()
    assert (target_dir / "hooks" / "hook_event_log.sh").exists()


def test_sync_codex_global_config_overwrites_invalid_hooks_json(tmp_path, mock_secrets_manager):
    """깨진 hooks.json이 있어도 Codex 동기화가 유효한 파일로 덮어쓴다."""
    project_root = tmp_path / "ai-env"
    global_dir = project_root / ".claude" / "global"
    global_dir.mkdir(parents=True)
    (global_dir / "CLAUDE.md").write_text("# Global Instructions")

    target_dir = tmp_path / "home" / ".codex"
    target_dir.mkdir(parents=True)
    hooks_json = target_dir / "hooks.json"
    hooks_json.write_text("{not-json")

    with (
        patch("ai_env.core.sync.get_project_root", return_value=project_root),
        patch("pathlib.Path.home", return_value=tmp_path / "home"),
    ):
        results = sync_codex_global_config()

    assert "AGENTS.md" in results
    assert "hooks.json" in results
    assert json.loads(hooks_json.read_text())["hooks"]["SessionEnd"]


def test_sync_codex_no_source(tmp_path, mock_secrets_manager):
    """소스 CLAUDE.md 없으면 빈 결과 반환."""
    project_root = tmp_path / "ai-env"
    project_root.mkdir(parents=True)

    with (
        patch("ai_env.core.sync.get_project_root", return_value=project_root),
        patch("pathlib.Path.home", return_value=tmp_path / "home"),
    ):
        results = sync_codex_global_config()

    assert results == {}


def test_sync_codex_includes_commands_and_profile(tmp_path, mock_secrets_manager):
    """Codex sync 시 commands/, agents/, project-profile.yaml도 미러."""
    project_root = tmp_path / "ai-env"
    global_dir = project_root / ".claude" / "global"
    global_dir.mkdir(parents=True)
    (global_dir / "CLAUDE.md").write_text("# Global")

    # commands/ 트리: 루트 .md + phases/ 하위 .md
    commands_dir = project_root / ".claude" / "commands"
    commands_dir.mkdir(parents=True)
    (commands_dir / "workflow.md").write_text("# workflow")
    (commands_dir / "phases").mkdir()
    (commands_dir / "phases" / "wf-init.md").write_text("# wf-init")

    # agents/ 트리
    agents_dir = project_root / ".claude" / "agents"
    agents_dir.mkdir()
    (agents_dir / "router.md").write_text("# router")

    # project-profile.yaml
    (project_root / ".claude" / "project-profile.yaml").write_text("project:\n  name: t\n")

    target_root = tmp_path / "home" / ".codex"

    with (
        patch("ai_env.core.sync.get_project_root", return_value=project_root),
        patch("pathlib.Path.home", return_value=tmp_path / "home"),
    ):
        results = sync_codex_global_config()

    # 결과에 commands/와 project-profile.yaml이 포함되어야 함
    assert any("commands/" in key for key in results), f"missing commands in {results}"
    assert any("agents/" in key for key in results), f"missing agents in {results}"
    assert "project-profile.yaml" in results

    # 실제 파일 검증
    assert (target_root / "commands" / "workflow.md").exists()
    assert (target_root / "commands" / "phases" / "wf-init.md").exists()
    assert (target_root / "agents" / "router.md").exists()
    assert (target_root / "project-profile.yaml").exists()


def test_sync_codex_commands_overwrite_clean(tmp_path, mock_secrets_manager):
    """Codex sync 두 번 호출해도 commands/ 트리가 깔끔하게 갱신됨."""
    project_root = tmp_path / "ai-env"
    global_dir = project_root / ".claude" / "global"
    global_dir.mkdir(parents=True)
    (global_dir / "CLAUDE.md").write_text("# G")

    commands_dir = project_root / ".claude" / "commands"
    commands_dir.mkdir(parents=True)
    (commands_dir / "first.md").write_text("# 1")

    target_root = tmp_path / "home" / ".codex"

    with (
        patch("ai_env.core.sync.get_project_root", return_value=project_root),
        patch("pathlib.Path.home", return_value=tmp_path / "home"),
    ):
        sync_codex_global_config()

    # 1차 sync 결과: first.md만 존재
    assert (target_root / "commands" / "first.md").exists()

    # 소스에서 first.md 제거하고 second.md 추가
    (commands_dir / "first.md").unlink()
    (commands_dir / "second.md").write_text("# 2")

    with (
        patch("ai_env.core.sync.get_project_root", return_value=project_root),
        patch("pathlib.Path.home", return_value=tmp_path / "home"),
    ):
        sync_codex_global_config()

    # 2차 sync 결과: first.md는 사라지고 second.md가 있어야 함
    assert not (target_root / "commands" / "first.md").exists()
    assert (target_root / "commands" / "second.md").exists()


def test_sync_hooks_directory(tmp_path):
    """hooks/ 디렉토리 동기화 및 .sh 실행 권한 확인."""
    src = tmp_path / "hooks"
    src.mkdir()
    (src / "session_start.sh").write_text("#!/usr/bin/env bash\necho start")
    (src / "session_end.sh").write_text("#!/usr/bin/env bash\necho end")
    (src / "pre_compact.sh").write_text("#!/usr/bin/env bash\necho compact")

    dst = tmp_path / "target" / "hooks"

    desc, count = _sync_file_or_dir(src, dst)

    assert count == 3
    assert "hooks/" in desc
    assert "3 scripts" in desc
    assert (dst / "session_start.sh").exists()
    assert (dst / "session_end.sh").exists()
    assert (dst / "pre_compact.sh").exists()

    # 실행 권한 확인
    for sh_file in dst.glob("*.sh"):
        mode = sh_file.stat().st_mode
        assert mode & stat.S_IXUSR, f"{sh_file.name} should be executable"


def test_sync_hooks_directory_dry_run(tmp_path):
    """hooks/ dry_run 시 파일 미복사."""
    src = tmp_path / "hooks"
    src.mkdir()
    (src / "session_start.sh").write_text("#!/usr/bin/env bash\necho start")

    dst = tmp_path / "target" / "hooks"

    desc, count = _sync_file_or_dir(src, dst, dry_run=True)

    assert count == 1
    assert not dst.exists()


def test_sync_hooks_overwrites_existing(tmp_path):
    """기존 hooks/ 디렉토리가 있으면 덮어쓰기."""
    src = tmp_path / "hooks"
    src.mkdir()
    (src / "session_start.sh").write_text("#!/usr/bin/env bash\necho new")

    dst = tmp_path / "target" / "hooks"
    dst.mkdir(parents=True)
    (dst / "old_hook.sh").write_text("#!/usr/bin/env bash\necho old")

    _sync_file_or_dir(src, dst)

    assert (dst / "session_start.sh").exists()
    assert not (dst / "old_hook.sh").exists()  # 기존 파일 제거됨


def test_sync_codex_agents_md_leaves_skill_list_to_codex(tmp_path, mock_secrets_manager):
    """AGENTS.md에는 스킬 목록을 넣지 않고, 스킬은 Codex 스킬 디렉터리로만 배포한다."""
    project_root = tmp_path / "ai-env"
    global_dir = project_root / ".claude" / "global"
    global_dir.mkdir(parents=True)
    (global_dir / "CLAUDE.md").write_text("# Global Instructions")

    # 스킬 생성
    skills_dir = project_root / "megan-harness" / "skills"
    (skills_dir / "task-impl").mkdir(parents=True)
    (skills_dir / "task-impl" / "SKILL.md").write_text(
        "---\nname: task-implement\ndescription: TDD 코드 구현\n---\n"
    )

    target_dir = tmp_path / "home" / ".codex"

    with (
        patch("ai_env.core.sync.get_project_root", return_value=project_root),
        patch("pathlib.Path.home", return_value=tmp_path / "home"),
    ):
        results = sync_codex_global_config()

    assert "AGENTS.md" in results
    agents_md = target_dir / "AGENTS.md"
    content = agents_md.read_text()
    assert "# Global Instructions" in content
    # Codex가 ~/.agents/skills의 이름·설명을 직접 읽으므로 AGENTS.md에 중복하지 않는다.
    assert "## Available Skills" not in content
    assert "TDD 코드 구현" not in content
    for skills_root in (target_dir / "skills", tmp_path / "home" / ".agents" / "skills"):
        assert (skills_root / "task-impl" / "SKILL.md").is_file()


def test_sync_codex_global_config_prunes_stale_skills_but_keeps_meta(
    tmp_path, mock_secrets_manager
):
    """Codex 동기화는 소스에 없는 stale 스킬을 제거하되, 시스템 메타 디렉토리는 보존.

    Codex 0.125+ 가 SKILL.md frontmatter를 엄격히 파싱하므로 stale 파일은
    경고를 유발한다. 따라서 ai-env가 관리하지 않는 외부 스킬(예: 'playwright')은
    제거하고, dotfile/`_`-prefix 디렉토리(`.system`)만 보존한다.
    """
    project_root = tmp_path / "ai-env"
    global_dir = project_root / ".claude" / "global"
    global_dir.mkdir(parents=True)
    (global_dir / "CLAUDE.md").write_text("# Global Instructions")

    skills_dir = project_root / "megan-harness" / "skills"
    (skills_dir / "research").mkdir(parents=True)
    (skills_dir / "research" / "SKILL.md").write_text("# research")

    target_dir = tmp_path / "home" / ".codex" / "skills"
    (target_dir / ".system").mkdir(parents=True)
    (target_dir / ".system" / ".codex-system-skills.marker").write_text("marker")
    (target_dir / "playwright").mkdir()
    (target_dir / "playwright" / "SKILL.md").write_text("# stale external")

    with (
        patch("ai_env.core.sync.get_project_root", return_value=project_root),
        patch("pathlib.Path.home", return_value=tmp_path / "home"),
    ):
        sync_codex_global_config()

    # 메타(.system)는 보존
    assert (target_dir / ".system" / ".codex-system-skills.marker").exists()
    # 소스에 없는 stale 스킬은 제거
    assert not (target_dir / "playwright").exists()
    # 소스의 신규 스킬은 정규화되어 추가
    assert (target_dir / "research" / "SKILL.md").exists()


def test_sync_codex_global_config_normalizes_skill_frontmatter(tmp_path, mock_secrets_manager):
    """Codex skills 동기화 시 느슨한 frontmatter를 유효 YAML로 변환한다."""
    project_root = tmp_path / "ai-env"
    global_dir = project_root / ".claude" / "global"
    global_dir.mkdir(parents=True)
    (global_dir / "CLAUDE.md").write_text("# Global Instructions")

    skills_dir = project_root / "megan-harness" / "skills"
    (skills_dir / "spark-debug").mkdir(parents=True)
    (skills_dir / "spark-debug" / "SKILL.md").write_text(
        """---
name: spark-debug
description: Spark application 디버깅 및 로그 모니터링 도구입니다.
  - Kerberos 인증 (kinit) 자동화
  - YARN application 상태 조회
---

# Spark Debug
"""
    )

    target_dir = tmp_path / "home" / ".codex"

    with (
        patch("ai_env.core.sync.get_project_root", return_value=project_root),
        patch("pathlib.Path.home", return_value=tmp_path / "home"),
    ):
        sync_codex_global_config()

    content = (target_dir / "skills" / "spark-debug" / "SKILL.md").read_text()
    assert content.startswith("---\nname: spark-debug\n")
    assert "description:" in content
    assert "Kerberos 인증" in content


def test_sync_claude_global_config_includes_hooks(tmp_path, mock_secrets_manager):
    """sync_claude_global_config에서 hooks/ 동기화 확인."""
    project_root = tmp_path / "ai-env"
    source_dir = project_root / ".claude"
    global_dir = source_dir / "global"
    global_dir.mkdir(parents=True)

    (global_dir / "CLAUDE.md").write_text("# Claude Global")
    (global_dir / "settings.json.template").write_text('{"key": "${API_KEY}"}')

    hooks_dir = source_dir / "hooks"
    hooks_dir.mkdir()
    (hooks_dir / "session_start.sh").write_text("#!/usr/bin/env bash\necho start")

    target_dir = tmp_path / "home" / ".claude"

    with (
        patch("ai_env.core.sync.get_project_root", return_value=project_root),
        patch("pathlib.Path.home", return_value=tmp_path / "home"),
    ):
        results = sync_claude_global_config()

    assert any("hooks/" in k for k in results)
    hooks_dst = target_dir / "hooks" / "session_start.sh"
    assert hooks_dst.exists()
    assert hooks_dst.stat().st_mode & stat.S_IXUSR


def test_sync_cmux_hooks_included_by_default(tmp_path, mock_secrets_manager):
    """cmux_enabled=true(기본값)일 때 cmux_notify.sh가 동기화되고 settings.json에 cmux 훅 포함."""
    project_root = tmp_path / "ai-env"
    source_dir = project_root / ".claude"
    global_dir = source_dir / "global"
    global_dir.mkdir(parents=True)

    (global_dir / "CLAUDE.md").write_text("# Claude Global")
    settings_content = """{
  "hooks": {
    "SessionStart": [{"matcher": "", "hooks": [
      {"type": "command", "command": "bash ~/.claude/hooks/session_start.sh"},
      {"type": "command", "command": "bash ~/.claude/hooks/cmux_notify.sh", "async": true}
    ]}],
    "Stop": [{"matcher": "", "hooks": [
      {"type": "command", "command": "bash ~/.claude/hooks/cmux_notify.sh", "async": true}
    ]}]
  }
}"""
    (global_dir / "settings.json.template").write_text(settings_content)

    hooks_dir = source_dir / "hooks"
    hooks_dir.mkdir()
    (hooks_dir / "session_start.sh").write_text("#!/usr/bin/env bash\necho start")
    (hooks_dir / "cmux_notify.sh").write_text("#!/usr/bin/env bash\necho cmux")

    config_dir = project_root / "config"
    config_dir.mkdir(parents=True)
    (config_dir / "settings.yaml").write_text("cmux_enabled: true\n")

    target_dir = tmp_path / "home" / ".claude"

    with (
        patch("ai_env.core.sync.get_project_root", return_value=project_root),
        patch("ai_env.core.config.get_project_root", return_value=project_root),
        patch("pathlib.Path.home", return_value=tmp_path / "home"),
    ):
        sync_claude_global_config()

    # cmux_notify.sh가 hooks에 복사됨
    assert (target_dir / "hooks" / "cmux_notify.sh").exists()
    # settings.json에 cmux 훅이 포함됨
    import json

    settings = json.loads((target_dir / "settings.json").read_text())
    assert "Stop" in settings["hooks"]


def test_sync_cmux_hooks_excluded_when_disabled(tmp_path, mock_secrets_manager):
    """cmux_enabled=false일 때 cmux_notify.sh 제외, settings.json에서 cmux 훅 제거."""
    project_root = tmp_path / "ai-env"
    source_dir = project_root / ".claude"
    global_dir = source_dir / "global"
    global_dir.mkdir(parents=True)

    (global_dir / "CLAUDE.md").write_text("# Claude Global")
    settings_content = """{
  "hooks": {
    "SessionStart": [{"matcher": "", "hooks": [
      {"type": "command", "command": "bash ~/.claude/hooks/session_start.sh"},
      {"type": "command", "command": "bash ~/.claude/hooks/cmux_notify.sh", "async": true}
    ]}],
    "Stop": [{"matcher": "", "hooks": [
      {"type": "command", "command": "bash ~/.claude/hooks/cmux_notify.sh", "async": true}
    ]}]
  }
}"""
    (global_dir / "settings.json.template").write_text(settings_content)

    hooks_dir = source_dir / "hooks"
    hooks_dir.mkdir()
    (hooks_dir / "session_start.sh").write_text("#!/usr/bin/env bash\necho start")
    (hooks_dir / "cmux_notify.sh").write_text("#!/usr/bin/env bash\necho cmux")

    config_dir = project_root / "config"
    config_dir.mkdir(parents=True)
    (config_dir / "settings.yaml").write_text("cmux_enabled: false\n")

    target_dir = tmp_path / "home" / ".claude"

    with (
        patch("ai_env.core.sync.get_project_root", return_value=project_root),
        patch("ai_env.core.config.get_project_root", return_value=project_root),
        patch("pathlib.Path.home", return_value=tmp_path / "home"),
    ):
        sync_claude_global_config()

    # cmux_notify.sh가 hooks에 없어야 함
    assert not (target_dir / "hooks" / "cmux_notify.sh").exists()
    # session_start.sh는 있어야 함
    assert (target_dir / "hooks" / "session_start.sh").exists()
    # settings.json에서 Stop 카테고리 제거 (cmux 전용이었으므로)
    import json

    settings = json.loads((target_dir / "settings.json").read_text())
    assert "Stop" not in settings["hooks"]
    # SessionStart는 남아있되, cmux 훅만 제거
    session_hooks = settings["hooks"]["SessionStart"][0]["hooks"]
    assert len(session_hooks) == 1
    assert "session_start.sh" in session_hooks[0]["command"]


# --- megan-harness own skills / agents 수집 (차단급 회귀 고정) ---


def test_collect_skill_sources_from_megan_harness(tmp_path):
    """megan-harness/skills/{category}/{skill}/ own 스킬이 수집된다."""
    project_root = tmp_path / "ai-env"
    harness_skills = project_root / "megan-harness" / "skills"

    (harness_skills / "obsidian" / "distill").mkdir(parents=True)
    (harness_skills / "obsidian" / "distill" / "SKILL.md").write_text("# distill")
    (harness_skills / "work" / "wrap-up").mkdir(parents=True)
    (harness_skills / "work" / "wrap-up" / "SKILL.md").write_text("# wrap-up")
    # SKILL.md 없는 디렉토리는 무시
    (harness_skills / "work" / "no-skill").mkdir()
    # underscore 카테고리는 무시
    (harness_skills / "_archive" / "old").mkdir(parents=True)
    (harness_skills / "_archive" / "old" / "SKILL.md").write_text("# old")

    sources = _collect_skill_sources(project_root)
    names = [s.name for s in sources]

    assert "distill" in names
    assert "wrap-up" in names
    assert "no-skill" not in names
    assert "old" not in names


def test_collect_skill_sources_megan_harness_wins_over_always_team(tmp_path):
    """이름 충돌 시 megan-harness own 스킬이 ALWAYS 팀 스킬을 이긴다 (first-wins)."""
    project_root = tmp_path / "ai-env"
    project_root.mkdir(parents=True)

    harness_skills = project_root / "megan-harness" / "skills"
    (harness_skills / "code" / "spark-debug").mkdir(parents=True)
    (harness_skills / "code" / "spark-debug" / "SKILL.md").write_text("# own spark-debug")

    cde_real = tmp_path / "cde-skills-repo"
    (cde_real / "spark-debug").mkdir(parents=True)
    (cde_real / "spark-debug" / "SKILL.md").write_text("# team spark-debug")
    (project_root / "cde-skills").symlink_to(cde_real)

    sources = _collect_skill_sources(project_root)
    matches = [s for s in sources if s.name == "spark-debug"]

    assert len(matches) == 1
    assert matches[0] == harness_skills / "code" / "spark-debug"


def test_collect_agent_sources_merges_and_dedups(tmp_path):
    """.claude/agents + megan-harness/agents 병합, stem 충돌 시 .claude 우선."""
    project_root = tmp_path / "ai-env"
    claude_agents = project_root / ".claude" / "agents"
    harness_agents = project_root / "megan-harness" / "agents"
    claude_agents.mkdir(parents=True)
    harness_agents.mkdir(parents=True)

    (claude_agents / "router.md").write_text("# legacy router")
    (harness_agents / "router.md").write_text("# harness router")
    (harness_agents / "curator.md").write_text("# curator")
    # 카테고리 하위 디렉토리도 수집
    (harness_agents / "ranking").mkdir()
    (harness_agents / "ranking" / "investigator.md").write_text("# investigator")
    # dot/underscore 는 제외
    (harness_agents / "_draft.md").write_text("# draft")
    (harness_agents / ".hidden.md").write_text("# hidden")

    sources = _collect_agent_sources(project_root)
    by_stem = {f.stem: f for f in sources}

    assert set(by_stem) == {"router", "curator", "investigator"}
    assert by_stem["router"] == claude_agents / "router.md"


def test_collect_agent_sources_missing_dirs(tmp_path):
    """agents 소스 디렉토리가 없으면 빈 리스트."""
    project_root = tmp_path / "ai-env"
    project_root.mkdir(parents=True)

    assert _collect_agent_sources(project_root) == []


def test_sync_claude_global_config_includes_megan_harness_agents(tmp_path, mock_secrets_manager):
    """megan-harness/agents 정의가 ~/.claude/agents 로 평탄화 배포된다."""
    project_root = tmp_path / "ai-env"
    global_dir = project_root / ".claude" / "global"
    global_dir.mkdir(parents=True)
    (global_dir / "CLAUDE.md").write_text("# Claude Global")

    harness_agents = project_root / "megan-harness" / "agents"
    (harness_agents / "ranking").mkdir(parents=True)
    (harness_agents / "curator.md").write_text("# curator")
    (harness_agents / "ranking" / "investigator.md").write_text("# investigator")

    target_dir = tmp_path / "home" / ".claude"

    with (
        patch("ai_env.core.sync.get_project_root", return_value=project_root),
        patch("pathlib.Path.home", return_value=tmp_path / "home"),
    ):
        results = sync_claude_global_config()

    assert any("agents/" in key for key in results), f"missing agents in {results}"
    assert (target_dir / "agents" / "curator.md").exists()
    # 카테고리 하위 파일도 평탄화되어 최상위로 배포된다
    assert (target_dir / "agents" / "investigator.md").exists()


def test_sync_codex_includes_megan_harness_agents(tmp_path, mock_secrets_manager):
    """megan-harness/agents 정의가 ~/.codex/agents 로도 배포된다."""
    project_root = tmp_path / "ai-env"
    global_dir = project_root / ".claude" / "global"
    global_dir.mkdir(parents=True)
    (global_dir / "CLAUDE.md").write_text("# Global")

    harness_agents = project_root / "megan-harness" / "agents"
    harness_agents.mkdir(parents=True)
    (harness_agents / "curator.md").write_text("# curator")

    target_root = tmp_path / "home" / ".codex"

    with (
        patch("ai_env.core.sync.get_project_root", return_value=project_root),
        patch("pathlib.Path.home", return_value=tmp_path / "home"),
    ):
        results = sync_codex_global_config()

    assert any("agents/" in key for key in results), f"missing agents in {results}"
    assert (target_root / "agents" / "curator.md").exists()


def test_detached_develop_checkout_needs_no_rebase(tmp_path: Path) -> None:
    """develop과 같은 detached checkout은 공용 임시 worktree를 만들지 않는다."""
    from ai_env.core.sync import _prepare_cde_ranking_skills_for_sync

    repo = tmp_path / "ranking"
    repo.mkdir()
    _git(repo, "init", "-q")
    _configure_git_user(repo)
    _write_skill(repo, "base-skill", "# base")
    _git(repo, "add", ".")
    _git(repo, "commit", "-q", "-m", "base")
    _git(repo, "branch", "-M", "develop")
    _git(repo, "checkout", "--detach", "-q")
    project = tmp_path / "ai-env"
    project.mkdir()

    assert _prepare_cde_ranking_skills_for_sync(project, repo) == repo
    assert not (project / ".claude/worktrees").exists()


def test_sync_codex_global_config_copies_exec_policy_rules(tmp_path, mock_secrets_manager):
    """Claude rules 미러 뒤에도 Codex 실행 정책 파일이 남는다."""
    project_root = tmp_path / "ai-env"
    global_dir = project_root / ".claude" / "global"
    global_dir.mkdir(parents=True)
    (global_dir / "CLAUDE.md").write_text("# Global Instructions")
    rules_dir = project_root / ".claude" / "rules"
    rules_dir.mkdir(parents=True)
    (rules_dir / "style.md").write_text("# style")
    policy_dir = project_root / ".codex" / "rules"
    policy_dir.mkdir(parents=True)
    (policy_dir / "ai-env.rules").write_text(
        'prefix_rule(pattern=["kubectl", "delete"], decision="prompt")\n'
    )

    target_rules = tmp_path / "home" / ".codex" / "rules"

    with (
        patch("ai_env.core.sync.get_project_root", return_value=project_root),
        patch("pathlib.Path.home", return_value=tmp_path / "home"),
    ):
        sync_codex_global_config()

    assert (target_rules / "style.md").exists()
    assert "kubectl" in (target_rules / "ai-env.rules").read_text()


def test_dirty_checkout_at_develop_uses_isolated_worktree(tmp_path: Path) -> None:
    """develop과 같은 커밋이어도 미커밋 변경이 있으면 원본을 전역 정본으로 쓰지 않는다."""
    from ai_env.core.sync import _prepare_cde_ranking_skills_for_sync

    repo = tmp_path / "ranking"
    repo.mkdir()
    _git(repo, "init", "-q")
    _configure_git_user(repo)
    _write_skill(repo, "base-skill", "# base")
    _git(repo, "add", ".")
    _git(repo, "commit", "-q", "-m", "base")
    _git(repo, "branch", "-M", "develop")
    _git(repo, "checkout", "-q", "-b", "work")
    _write_skill(repo, "base-skill", "# 작업 중")
    project = tmp_path / "ai-env"
    project.mkdir()

    prepared = _prepare_cde_ranking_skills_for_sync(project, repo)
    assert prepared != repo


def test_instruction_sync_keeps_codex_exec_policy(tmp_path: Path) -> None:
    """지침 전용 배포가 rules를 교체해도 Codex 실행 정책 파일은 남는다."""
    from ai_env.core.sync import sync_agent_instructions

    project_root = tmp_path / "ai-env"
    (project_root / ".claude" / "global").mkdir(parents=True)
    (project_root / ".claude" / "global" / "CLAUDE.md").write_text("# Global")
    (project_root / ".claude" / "rules").mkdir(parents=True)
    (project_root / ".claude" / "rules" / "style.md").write_text("# style")
    (project_root / ".codex" / "rules").mkdir(parents=True)
    (project_root / ".codex" / "rules" / "ai-env.rules").write_text("# policy\n")
    user_rules = tmp_path / "home" / ".codex" / "rules"
    user_rules.mkdir(parents=True)
    (user_rules / "local.rules").write_text("# user policy\n")
    (user_rules / "default.rules").write_text("# user default\n")

    with (
        patch("ai_env.core.sync.get_project_root", return_value=project_root),
        patch("pathlib.Path.home", return_value=tmp_path / "home"),
    ):
        sync_agent_instructions()

    assert (tmp_path / "home" / ".codex" / "rules" / "ai-env.rules").exists()
    assert (tmp_path / "home" / ".codex" / "rules" / "style.md").exists()
    assert (user_rules / "local.rules").read_text() == "# user policy\n"
    assert (user_rules / "default.rules").read_text() == "# user default\n"
