"""Runs headless Claude Code with nothing but the tools we hand it."""
from __future__ import annotations

import json
import os
import subprocess
import tempfile

DEFAULT_MODEL = "claude-opus-5-6"


def ask(prompt: str, system: str, model: str, budget: float, *, extra: list[str] = (), timeout: int = 900, log=None) -> dict:
    """Returns Claude Code's final result message. No built-in tools, no user settings, no other MCP servers."""
    env = {k: v for k, v in os.environ.items() if k not in ("CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT")}
    env |= {"MCP_TOOL_TIMEOUT": "900000", "MCP_TIMEOUT": "60000", "ENABLE_TOOL_SEARCH": "false"}
    cmd = ["claude", "-p", "--model", model, "--system-prompt", system, "--tools", "", "--setting-sources", "", "--strict-mcp-config",
           "--no-session-persistence", "--permission-mode", "dontAsk", "--max-budget-usd", str(budget),
           "--output-format", "stream-json", "--verbose", *extra]
    with tempfile.TemporaryDirectory() as cwd:
        try:
            p = subprocess.run(cmd, input=prompt, capture_output=True, text=True, cwd=cwd, env=env, timeout=timeout)
            out, err = p.stdout, p.stderr
        except subprocess.TimeoutExpired as e:
            out, err = (e.stdout or b"").decode(errors="replace"), "timed out"
    if log:
        log.write_text(out)
    last = {}
    for line in out.splitlines():
        try:
            m = json.loads(line)
        except ValueError:
            continue
        if m.get("type") == "result":
            last = m
    return last or {"is_error": True, "subtype": "no_result", "result": err[-500:], "total_cost_usd": None}
