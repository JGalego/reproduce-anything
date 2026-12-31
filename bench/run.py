"""Run the benchmark. The tool never sees the fix; it is only used afterwards, to grade.

usage: run.py {dev|test} RUN_NAME [--workers N]
"""
import argparse
import concurrent.futures as cf
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from reproduce_anything import agent, gate, sandbox  # noqa: E402

HERE = Path(__file__).parent
CACHE = HERE / ".cache"


def one(bug, run_dir):
    out = run_dir / bug["id"]
    image, src = f"repro-bench:{bug['id']}", CACHE / "bugs" / bug["id"]
    r = agent.reproduce(src / "report.md", image, bug["project"], out)
    row = dict(id=bug["id"], claimed=r["status"] == "reproduced", status=r["status"], seconds=r["seconds"], turns=r["turns"],
               submissions=len(r["submissions"]), cost=round((r["agent_cost"] or 0) + r["judge_cost"], 3), detail=r.get("reason", ""))
    if row["claimed"]:
        s = r["submissions"][-1]
        v = gate.check_fix(lambda: sandbox.Sandbox(image, bug["project"]), s["path"], s["code"], (src / "fix.patch").read_text())
        row |= dict(verified=v.ok, detail=v.reason, path=s["path"])
        (out / "fix_output.txt").write_text(v.output)
        (out / Path(s["path"]).name).write_text(s["code"])
    else:
        row["verified"] = False
    (out / "row.json").write_text(json.dumps(row, indent=1))
    mark = "REAL " if row["verified"] else "WRONG" if row["claimed"] else "none "
    print(f"{mark} {row['seconds']:>4}s ${row['cost']:<5} subs={row['submissions']} {row['id']}  {row['detail'][:150]}", flush=True)
    return row


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("split", choices=["dev", "test"])
    ap.add_argument("name")
    ap.add_argument("--workers", type=int, default=5)
    a = ap.parse_args()
    bugs = [b for b in json.loads((HERE / "bugs.json").read_text())["bugs"] if b["split"] == a.split]
    run_dir = CACHE / "runs" / a.name
    run_dir.mkdir(parents=True, exist_ok=False)

    def safe(b):
        try:
            return one(b, run_dir)
        except Exception as e:
            print(f"CRASH {b['id']} {type(e).__name__}: {str(e)[:300]}", flush=True)
            return dict(id=b["id"], claimed=False, verified=False, status="crash", detail=str(e)[:300], cost=0, seconds=0, turns=0, submissions=0)

    with cf.ThreadPoolExecutor(a.workers) as pool:
        rows = list(pool.map(safe, bugs))
    claimed, real = sum(r["claimed"] for r in rows), sum(r["verified"] for r in rows)
    summary = dict(bugs=len(rows), claimed=claimed, verified=real, wrong=claimed - real, not_reproduced=len(rows) - claimed,
                   crashes=sum(r["status"] == "crash" for r in rows), cost=round(sum(r["cost"] for r in rows), 2))
    (HERE / f"results-{a.name}.json").write_text(json.dumps(dict(summary=summary, rows=rows), indent=1) + "\n")
    print(json.dumps(summary))


if __name__ == "__main__":
    main()
