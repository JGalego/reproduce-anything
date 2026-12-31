"""MCP server (stdio) that gives the agent its only three tools. Runs on the host, acts in the sandbox.

usage: python -m reproduce_anything.server JOB_JSON
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from . import gate, judge
from .sandbox import Sandbox

MAX_SUBMISSIONS = 5
TOOLS = [
    {"name": "run",
     "description": "Run a bash command in the sandbox, starting in the project root. The project is installed and there is no network. "
                    "Files you change here are for exploring only: submitted tests run on a clean copy.",
     "inputSchema": {"type": "object", "required": ["command"], "additionalProperties": False, "properties": {
         "command": {"type": "string"},
         "timeout": {"type": "integer", "description": "Seconds, at most 120. Default 60."}}}},
    {"name": "submit",
     "description": f"Submit the finished test. It runs {gate.RUNS} times on a clean copy of the broken code, and must fail every time because of the "
                    f"reported bug. If it is rejected you get the reason and can try again, up to {MAX_SUBMISSIONS} submissions.",
     "inputSchema": {"type": "object", "required": ["path", "code", "symptom_quote"], "additionalProperties": False, "properties": {
         "path": {"type": "string", "description": "New test file, relative to the project root, next to the project's own tests."},
         "code": {"type": "string", "description": "Full contents of the file. Exactly one test."},
         "symptom_quote": {"type": "string", "description": "The words in the report that describe the wrong behavior this test shows, copied exactly."}}}},
    {"name": "give_up",
     "description": "Report that the bug could not be reproduced here. Use this instead of submitting a test you do not believe in.",
     "inputSchema": {"type": "object", "required": ["reason", "tried"], "additionalProperties": False, "properties": {
         "reason": {"type": "string"},
         "tried": {"type": "array", "items": {"type": "string"}}}}},
]


def clip(s: str, limit: int = 12000) -> str:
    return s if len(s) <= limit else f"{s[:limit // 2]}\n... [{len(s) - limit} characters cut] ...\n{s[-limit // 2:]}"


class Job:
    def __init__(self, spec: dict):
        self.spec = spec
        self.report = Path(spec["report"]).read_text()
        self.out = Path(spec["out"])
        self.box = Sandbox(spec["image"], spec["project"])
        self.state = {"status": "unfinished", "submissions": []}

    def save(self):
        (self.out / "state.json").write_text(json.dumps(self.state, indent=1))

    def run(self, command, timeout=60):
        rc, out = self.box.run(command, max(1, min(int(timeout), 120)))
        return f"exit code {rc}{' (timed out)' if rc in (124, 137) else ''}\n{clip(out)}"

    def submit(self, path, code, symptom_quote):
        if self.state["status"] != "unfinished":
            return f"Already finished: {self.state['status']}."
        if len(self.state["submissions"]) >= MAX_SUBMISSIONS:
            return "No submissions left. Call give_up."
        v = gate.check(lambda: Sandbox(self.spec["image"], self.spec["project"]), path, code, symptom_quote, self.report)
        entry = {"path": path, "code": code, "symptom_quote": symptom_quote, "ok": v.ok, "reason": v.reason, "output": clip(v.output, 6000)}
        if v.ok:
            j = judge.same_bug(self.report, code, clip(v.output, 6000), self.spec["model"])
            entry |= {"judge": j}
            if not j["same_bug"]:
                entry |= {"ok": False, "reason": f"it fails reliably, but not because of the reported bug: {j['reason']}"}
        self.state["submissions"].append(entry)
        if entry["ok"]:
            self.state["status"] = "reproduced"
        self.save()
        if entry["ok"]:
            return f"Accepted: {v.reason}. You are done."
        left = MAX_SUBMISSIONS - len(self.state["submissions"])
        return f"Rejected: {entry['reason']}\n{left} submissions left.\n\nLast output:\n{clip(v.output, 6000)}"

    def give_up(self, reason, tried):
        if self.state["status"] == "unfinished":
            self.state |= {"status": "not reproduced", "reason": reason, "tried": tried}
            self.save()
        return "Recorded. You are done."


def serve(job: Job, stdin=sys.stdin, stdout=sys.stdout):
    for line in stdin:
        msg = json.loads(line)
        if "id" not in msg:
            continue
        method, params, reply = msg["method"], msg.get("params") or {}, {}
        if method == "initialize":
            reply = {"result": {"protocolVersion": params.get("protocolVersion", "2025-06-18"), "capabilities": {"tools": {}},
                                "serverInfo": {"name": "repro", "version": "0"}}}
        elif method == "tools/list":
            reply = {"result": {"tools": TOOLS}}
        elif method == "tools/call" and params.get("name") in {t["name"] for t in TOOLS}:
            try:
                text, bad = getattr(job, params["name"])(**(params.get("arguments") or {})), False
            except Exception as e:  # the agent should see the problem, not a dead server
                text, bad = f"{type(e).__name__}: {e}", True
            reply = {"result": {"content": [{"type": "text", "text": text}], "isError": bad}}
        elif method == "ping":
            reply = {"result": {}}
        else:
            reply = {"error": {"code": -32601, "message": f"unknown method {method}"}}
        stdout.write(json.dumps({"jsonrpc": "2.0", "id": msg["id"], **reply}) + "\n")
        stdout.flush()


if __name__ == "__main__":
    job = Job(json.loads(Path(sys.argv[1]).read_text()))
    job.save()
    with job.box:
        serve(job)
