import io
import json

from reproduce_anything import judge, server


class FakeJob:
    def run(self, command, timeout=60): return f"ran {command}"
    def submit(self, **kw): raise ValueError("boom")


def call(*msgs):
    out = io.StringIO()
    server.serve(FakeJob(), io.StringIO("".join(json.dumps(m) + "\n" for m in msgs)), out)
    return [json.loads(line) for line in out.getvalue().splitlines()]


def test_handshake_and_tools():
    init, tools = call({"id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}},
                       {"method": "notifications/initialized"}, {"id": 2, "method": "tools/list"})
    assert init["result"]["protocolVersion"] == "2025-06-18"
    assert [t["name"] for t in tools["result"]["tools"]] == ["run", "submit", "give_up"]


def test_errors_reach_the_agent_and_do_not_stop_the_server():
    bad, good, unknown = call(
        {"id": 1, "method": "tools/call", "params": {"name": "submit", "arguments": {}}},
        {"id": 2, "method": "tools/call", "params": {"name": "run", "arguments": {"command": "ls"}}},
        {"id": 3, "method": "tools/call", "params": {"name": "__init__", "arguments": {}}})
    assert bad["result"]["isError"] and "boom" in bad["result"]["content"][0]["text"]
    assert good["result"]["content"][0]["text"] == "ran ls"
    assert "error" in unknown


def test_judge_fails_closed():
    assert judge.parse('```json\n{"same_bug": true, "reason": "yes"}\n```')["same_bug"] is True
    for text in ("", None, "sure!", '{"reason": "x"}', '{"same_bug": "true"}'):
        assert judge.parse(text)["same_bug"] is False
