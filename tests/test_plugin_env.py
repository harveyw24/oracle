import json

from oracle.calibrate import session_command


def mcp_server(command: list[str]) -> dict:
    return json.loads(command[command.index("--mcp-config") + 1])["mcpServers"]["oracle"]


def test_plugin_session_gets_the_arms_model_and_trace_path_through_mcp_env(tmp_path):
    trace = tmp_path / "graph.json"
    command = session_command(
        "claude-haiku-5-5", plugin=True, extraction_model="claude:claude-haiku-5-5", trace_file=trace
    )
    assert mcp_server(command)["env"] == {
        "ORACLE_EXTRACTION_MODEL": "claude:claude-haiku-5-5",
        "ORACLE_TRACE_FILE": str(trace),
    }
    assert "env" not in mcp_server(session_command("claude-haiku-5-5", plugin=True))
