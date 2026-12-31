"""Rebuild the benchmark from bugs.json: a sandbox image, the report and the real fix for each bug.

usage: prepare.py [BUG_ID ...]     (default: all; needs Docker, git and gh)
"""
import concurrent.futures as cf
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from reproduce_anything import cli, sandbox  # noqa: E402

HERE = Path(__file__).parent
CACHE = HERE / ".cache"
TEST_FILE = re.compile(r"(^|/)(tests?|testing|pytests)/|(^|/)test_[^/]*\.py$|_test\.py$|(^|/)conftest\.py$")


def git(d, *a):
    p = subprocess.run(["git", "-C", str(d), *a], capture_output=True, text=True, errors="replace", timeout=180)
    if p.returncode:
        raise RuntimeError(f"git {a[0]}: {p.stderr[-300:]}")
    return p.stdout


def prepare(bug):
    url, clone, out = f"https://github.com/{bug['repo']}", CACHE / "git" / bug["id"], CACHE / "bugs" / bug["id"]
    if not (clone / ".git").exists():
        clone.mkdir(parents=True, exist_ok=True)
        git(clone, "init", "-q")
        git(clone, "fetch", "-q", "--depth", "1", "--no-tags", url, bug["base"], bug["fix"])
    # The fix without its tests, so that only the generated test can fail or pass.
    source = [p for p in git(clone, "diff", "--name-only", bug["base"], bug["fix"]).splitlines() if not TEST_FILE.search(p)]
    out.mkdir(parents=True, exist_ok=True)
    (out / "fix.patch").write_text(git(clone, "diff", "--binary", bug["base"], bug["fix"], "--", *source))
    (out / "report.md").write_text(cli.read_report(bug["issue"])[0])
    sandbox.build(url, bug["base"], f"repro-bench:{bug['id']}", bug["project"], before=bug["merged"])


def main():
    bugs = [b for b in json.loads((HERE / "bugs.json").read_text())["bugs"] if not sys.argv[1:] or b["id"] in sys.argv[1:]]
    failed = 0
    with cf.ThreadPoolExecutor(4) as pool:
        for bug, f in [(b, pool.submit(prepare, b)) for b in bugs]:
            error = f.exception()
            failed += bool(error)
            print(f"{'FAILED' if error else 'ready '} {bug['id']}  {str(error or '')[-200:]}", flush=True)
    return failed


if __name__ == "__main__":
    sys.exit(main())
