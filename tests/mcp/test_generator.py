"""Tests for MCP config generator."""

import tomllib
from unittest.mock import MagicMock, patch

import pytest
from ai_env.core.config import MCPServerConfig, Settings
from ai_env.mcp.generator import MCPConfigGenerator


class TestGenerateCodexConfig:
    """generate_codex() 테스트"""

    def _make_generator(self, mcp_servers: dict[str, MCPServerConfig]) -> MCPConfigGenerator:
        """테스트용 generator 생성"""
        secrets = MagicMock()
        secrets.get.side_effect = lambda key, default="": {
            "TEST_SSE_URL": "https://example.com/sse",
            "TEST_TOKEN": "token",
        }.get(key, default)
        secrets.substitute.side_effect = lambda value: value

        with (
            patch("ai_env.mcp.generator.load_mcp_config") as mock_mcp,
            patch("ai_env.mcp.generator.load_settings") as mock_settings,
        ):
            mock_mcp.return_value = MagicMock(mcp_servers=mcp_servers)
            mock_settings.return_value = Settings()
            return MCPConfigGenerator(secrets)

    def test_codex_tool_filter_preserves_allowlist_and_empty_deny_all(self) -> None:
        """조회 allowlist와 빈 목록을 보존하고 다른 클라이언트에는 전달하지 않는다."""
        for tools in (["get_tables", "search_db_groups"], []):
            gen = self._make_generator(
                {
                    "dbox": MCPServerConfig(
                        command="npx", targets=["codex", "claude_local"], enabled_tools=tools
                    )
                }
            )
            config = tomllib.loads(gen.generate_codex())["mcp_servers"]["dbox"]
            assert config["enabled_tools"] == tools
            assert "enabled_tools" not in gen.generate_claude_user_mcp_servers()["dbox"]

    def test_default_startup_timeout_for_codex(self):
        """codex 타겟은 기본 startup_timeout_sec=30 적용."""
        gen = self._make_generator(
            {
                "sample": MCPServerConfig(
                    enabled=True,
                    type="stdio",
                    command="npx",
                    args=["-y", "@example/mcp"],
                    targets=["codex"],
                )
            }
        )

        result = gen.generate_codex()
        assert "[mcp_servers.sample]" in result
        assert "startup_timeout_sec = 30" in result

    def test_custom_startup_timeout_for_codex(self):
        """startup_timeout_sec 지정 시 custom 값 반영."""
        gen = self._make_generator(
            {
                "sample": MCPServerConfig(
                    enabled=True,
                    type="stdio",
                    command="npx",
                    args=["-y", "@example/mcp"],
                    targets=["codex"],
                    startup_timeout_sec=75,
                )
            }
        )

        result = gen.generate_codex()
        assert "[mcp_servers.sample]" in result
        assert "startup_timeout_sec = 75" in result

    @patch("ai_env.mcp.generator.load_settings")
    def test_default_codex_model_is_set(self, mock_settings):
        """codex config는 기본 모델을 settings에서 가져와 설정."""
        secrets = MagicMock()
        secrets.get.side_effect = lambda key, default="": {
            "TEST_SSE_URL": "https://example.com/sse",
            "TEST_TOKEN": "token",
        }.get(key, default)
        secrets.substitute.side_effect = lambda value: value

        with patch("ai_env.mcp.generator.load_mcp_config") as mock_mcp:
            mock_mcp.return_value = MagicMock(mcp_servers={})
            mock_settings.return_value = Settings(
                codex_model="gpt-5.5", codex_model_reasoning_effort="xhigh"
            )
            gen = MCPConfigGenerator(secrets)

        result = gen.generate_codex()

        assert 'model = "gpt-5.5"' in result
        assert 'model_reasoning_effort = "xhigh"' in result

    def test_custom_startup_timeout_for_codex_sse(self):
        """SSE 서버도 startup_timeout_sec 반영."""
        gen = self._make_generator(
            {
                "sse-sample": MCPServerConfig(
                    enabled=True,
                    type="sse",
                    url_env="TEST_SSE_URL",
                    targets=["codex"],
                    startup_timeout_sec=40,
                )
            }
        )

        result = gen.generate_codex()
        assert "[mcp_servers.sse-sample]" in result
        assert 'url = "https://example.com/sse"' in result
        assert 'type = "sse"' not in result
        assert "startup_timeout_sec = 40" in result

    def test_http_server_emits_codex_url_and_claude_type(self):
        """HTTP 서버는 Codex에 url만, Claude에는 type과 url을 직렬화한다."""
        secrets = MagicMock()
        secrets.get.side_effect = lambda key, default="": {
            "TEST_HTTP_URL": "https://example.com/stream",
        }.get(key, default)
        secrets.substitute.side_effect = lambda value: value

        with (
            patch("ai_env.mcp.generator.load_mcp_config") as mock_mcp,
            patch("ai_env.mcp.generator.load_settings") as mock_settings,
        ):
            mock_mcp.return_value = MagicMock(
                mcp_servers={
                    "http-sample": MCPServerConfig(
                        enabled=True,
                        type="http",
                        url_env="TEST_HTTP_URL",
                        targets=["codex", "claude_local"],
                    )
                }
            )
            mock_settings.return_value = Settings()
            gen = MCPConfigGenerator(secrets)

        # Codex config.toml
        codex_result = gen.generate_codex()
        assert "[mcp_servers.http-sample]" in codex_result
        assert 'url = "https://example.com/stream"' in codex_result
        assert 'type = "http"' not in codex_result

        # Claude user scope dict
        claude_servers = gen.generate_claude_user_mcp_servers()
        assert claude_servers["http-sample"] == {
            "type": "http",
            "url": "https://example.com/stream",
        }

    def test_codex_config_structure(self):
        """Codex config.toml 기본 구조 확인 (0.113.0+ 호환)."""
        gen = self._make_generator({})
        result = gen.generate_codex()

        # 0.113.0에서 제거된 필드가 없어야 함
        assert "approval_policy" not in result
        assert "sandbox_mode" not in result
        assert "trust_level" not in result
        assert "[permissions]" not in result
        # 필수 필드 존재
        assert 'model = "gpt-6.2-sol"' in result
        assert "[env]" not in result
        assert "[features]" not in result
        assert "rmcp_client" not in result
        assert "teammateMode" not in result  # teammateMode는 제거됨

    def test_merge_codex_config_preserves_app_managed_sections(self):
        """전역 Codex config 저장 시 앱/플러그인 관리 섹션은 보존."""
        existing = """model = "old"
notify = ["app", "turn-ended"]

[env]
EXISTING_ENV = "1"

[features]
rmcp_client = false
js_repl = false

[mcp_servers.brave-search]
command = "old"
args = ["old-package"]

[mcp_servers.node_repl]
command = "/Applications/Codex.app/node_repl"
args = []

[projects."~/work/glasslego/ai-env"]
trust_level = "trusted"

[plugins."browser@openai-bundled"]
enabled = true
"""
        generated = """model = "gpt-5.5"
model_reasoning_effort = "xhigh"

[mcp_servers.brave-search]
command = "npx"
args = ["-y", "@modelcontextprotocol/server-brave-search"]
startup_timeout_sec = 30
"""

        result = MCPConfigGenerator.merge_codex_config(existing, generated)

        assert 'model = "gpt-5.5"' in result
        assert 'model_reasoning_effort = "xhigh"' in result
        assert 'notify = ["app", "turn-ended"]' in result
        assert "[env]" in result
        assert 'EXISTING_ENV = "1"' in result
        assert "[features]" in result
        assert "rmcp_client = false" in result
        assert "js_repl = false" in result
        assert 'command = "old"' not in result
        assert "@modelcontextprotocol/server-brave-search" in result
        assert "[mcp_servers.node_repl]" in result
        assert '[projects."~/work/glasslego/ai-env"]' in result
        assert '[plugins."browser@openai-bundled"]' in result


class TestSaveAllTargets:
    """save_all이 Claude+Codex 타겟만 생성한다."""

    def _make_generator(self) -> MCPConfigGenerator:
        secrets = MagicMock()
        secrets.get.return_value = ""
        secrets.substitute.side_effect = lambda value: value
        secrets.export_to_shell.return_value = ""

        with (
            patch("ai_env.mcp.generator.load_mcp_config") as mock_mcp,
            patch("ai_env.mcp.generator.load_settings") as mock_settings,
        ):
            mock_mcp.return_value = MagicMock(mcp_servers={})
            mock_settings.return_value = Settings()
            return MCPConfigGenerator(secrets)

    def test_save_all_dry_run_emits_only_supported_targets(self):
        gen = self._make_generator()
        result = gen.save_all(dry_run=True)
        assert set(result.keys()) == {
            "claude_desktop",
            "codex_desktop",
            "codex_global",
            "claude_local",
            "codex_local",
            "shell_exports",
        }

    def test_invalid_codex_merge_does_not_overwrite_existing(self, tmp_path):
        """병합 결과가 올바른 TOML이 아니면 기존 Codex 설정을 그대로 둔다."""
        gen = self._make_generator()
        target = tmp_path / "config.toml"
        target.write_text('model = "keep"\n')
        with patch.object(MCPConfigGenerator, "merge_codex_config", return_value="model = [\n"):
            try:
                gen._save_config("codex_global", str(target), 'model = "new"\n', dry_run=False)
            except ValueError:
                pass
            else:
                raise AssertionError("invalid TOML merge must raise")
        assert target.read_text() == 'model = "keep"\n'


class TestDestructiveDenyRules:
    """파괴적 삭제 명령 deny 규칙 회귀 가드.

    rm -rf 와 hdfs dfs -rm -r 계열은 어떤 형태로도 차단되어야 한다.
    """

    def test_rm_rf_root_and_home_blocked(self):
        rules = MCPConfigGenerator.RM_RF_DENY_RULES
        assert "Bash(rm -rf /)" in rules
        assert "Bash(rm -rf /*)" in rules
        assert "Bash(rm -rf ~)" in rules
        assert "Bash(rm -rf ~/*)" in rules

    def test_hdfs_recursive_delete_blocked(self):
        """HDFS recursive 삭제 명령의 모든 변형이 deny에 포함되어야 한다."""
        rules = MCPConfigGenerator.RM_RF_DENY_RULES
        for required in (
            "Bash(hdfs dfs -rm -r:*)",
            "Bash(hdfs dfs -rm -rf:*)",
            "Bash(hdfs dfs -rm -r -f:*)",
            "Bash(hdfs dfs -rmr:*)",
        ):
            assert required in rules, f"missing HDFS deny rule: {required}"


def test_preference_merge_preserves_native_state_and_unmanaged_keys() -> None:
    """선호 설정 일부만 갱신해도 모델·권한·앱 상태·다른 section을 보존한다."""
    import tomllib

    existing = """model = "selected-model"
approval_policy = "never"
[features]
memories = true
[tui]
show_tooltips = true
screen_reader_detection_done = true
[tui.model_availability_nux]
"selected-model" = 4
[history]
max_bytes = 12345
"""
    patch = """model_verbosity = "low"
[tui]
show_tooltips = false
animations = false
[history]
persistence = "save-all"
"""
    merged = MCPConfigGenerator.merge_codex_config(existing, patch)
    data = tomllib.loads(merged)
    assert data["model"] == "selected-model"
    assert data["approval_policy"] == "never"
    assert data["features"] == {"memories": True}
    assert data["tui"]["screen_reader_detection_done"] is True
    assert data["tui"]["model_availability_nux"] == {"selected-model": 4}
    assert data["tui"]["show_tooltips"] is False
    assert data["history"] == {"max_bytes": 12345, "persistence": "save-all"}
    assert tomllib.loads(MCPConfigGenerator.merge_codex_config(merged, patch)) == data


def test_validated_codex_merge_rejects_lost_array_tables():
    """[[skills.config]] 항목이 병합에서 사라지면 저장하지 않는다."""
    existing = """model = "old"

[[skills.config]]
name = "a"

[[skills.config]]
name = "b"
"""
    with pytest.raises(ValueError, match="skills"):
        MCPConfigGenerator.validated_codex_merge(existing, 'model = "new"\n')


def test_validated_codex_merge_keeps_managed_updates():
    existing = 'model = "old"\n\n[projects."~/x"]\ntrust_level = "trusted"\n'
    merged = MCPConfigGenerator.validated_codex_merge(existing, 'model = "new"\n')
    data = tomllib.loads(merged)
    assert data["model"] == "new"
    assert data["projects"]["~/x"]["trust_level"] == "trusted"


def test_validated_codex_merge_replaces_managed_mcp_block():
    """관리 MCP 서버 블록은 사용자 키가 있어도 생성 결과로 교체된다."""
    existing = """[mcp_servers.ctx]
command = "old"
tool_timeout_sec = 99
"""
    generated = """[mcp_servers.ctx]
command = "npx"
"""
    merged = tomllib.loads(MCPConfigGenerator.validated_codex_merge(existing, generated))
    assert merged["mcp_servers"]["ctx"]["command"] == "npx"
