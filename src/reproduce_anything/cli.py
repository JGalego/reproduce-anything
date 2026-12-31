"""reproduce: turn a bug report into a small failing test."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

from . import agent, claude, gate, sandbox

ISSUE = re.compile(r"https://github\.com/([\w.-]+/[\w.-]+)/issues/(\d+)")


def read_report(arg: str) -> tuple[str, str | None]:
    """A GitHub issue URL, a file, or - for stdin. Returns the text and the repository, if known."""
    if m := ISSUE.match(arg):
        p = subprocess.run(["gh", "api", f"repos/{m[1]}/issues/{m[2]}"], capture_output=True, text=True)
        if p.returncode:
            sys.exit(f"could not read the issue with gh: {p.stderr.strip()}")
        d = json.loads(p.stdout)
        return f"# {d['title']}\n\n{d['body'] or ''}\n", f"https://github.com/{m[1]}"
    return (sys.stdin.read() if arg == "-" else Path(arg).read_text()), None


def resolve(source: str, commit: str) -> str:
    where = ["-C", source, "rev-parse", f"{commit}^{{commit}}"] if Path(source).exists() else ["ls-remote", source, commit]
    if not Path(source).exists() and re.fullmatch(r"[0-9a-f]{40}", commit):
        return commit
    p = subprocess.run(["git", *where], capture_output=True, text=True)
    if p.returncode or not p.stdout.strip():
        sys.exit(f"cannot find commit {commit} in {source}")
    return p.stdout.split()[0]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="reproduce", description=__doc__)
    ap.add_argument("report", help="GitHub issue URL, a file with the report, stack trace or CI log, or - for stdin")
    ap.add_argument("--repo", help="path or git URL of the project (default: the issue's repository, else .)")
    ap.add_argument("--commit", default="HEAD", help="commit where the bug exists (default: HEAD)")
    ap.add_argument("--project", default=".", help="subdirectory that holds the Python project")
    ap.add_argument("--fix", type=Path, help="patch that fixes the bug; the test must pass with it applied")
    ap.add_argument("--out", type=Path, default=Path("repro-out"), help="where to write the test and the evidence")
    ap.add_argument("--model", default=claude.DEFAULT_MODEL)
    ap.add_argument("--budget", type=float, default=1.5, help="most to spend on the agent, in USD (default: 1.5)")
    a = ap.parse_args(argv)

    report, issue_repo = read_report(a.report)
    source = a.repo or issue_repo or "."
    commit = resolve(source, a.commit)
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "report.md").write_text(report)
    image = "reproduce-anything:" + hashlib.sha256(f"{Path(source).resolve() if Path(source).exists() else source}@{commit}/{a.project}".encode()).hexdigest()[:16]
    if sandbox.docker("image", "inspect", image, check=False).returncode:
        print(f"Building a sandbox for {source} at {commit[:10]} ...", file=sys.stderr)
        sandbox.build(source, commit, image, a.project)
    print("Reproducing ...", file=sys.stderr)
    r = agent.reproduce(a.out / "report.md", image, a.project, a.out, a.model, a.budget)
    cost = (r["agent_cost"] or 0) + r["judge_cost"]
    if r["status"] != "reproduced":
        print(f"NOT REPRODUCED: {r.get('reason')}")
        for t in r.get("tried", []):
            print(f"  tried: {t}")
        print(f"({r['seconds']}s, ${cost:.2f})")
        return 1
    s = r["submissions"][-1]
    test = a.out / Path(s["path"]).name
    test.write_text(s["code"])
    print(f"REPRODUCED: {s['reason']}\n  shows: \"{s['symptom_quote']}\"\n  test:  {test}  (belongs at {s['path']})")
    if a.fix:
        v = gate.check_fix(lambda: sandbox.Sandbox(image, a.project), s["path"], s["code"], a.fix.read_text())
        print(f"  fix:   {v.reason}")
        if not v.ok:
            return 1
    print(f"({r['seconds']}s, ${cost:.2f})")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except sandbox.SandboxError as e:
        sys.exit(f"sandbox: {e}")
