"""Runs inside the build container: install the project and its test dependencies.

usage: install_project.py PROJECT_DIR
Writes /work/meta.json with the extra pytest flags the project needs.
"""
import glob
import json
import os
import re
import subprocess
import sys
import tomllib

TEST_NAMES = re.compile(r"^(tests?|testing|dev|develop|development|all[-_]?tests?|unit[-_]?tests?|ci)$", re.I)
HEAVY = re.compile(r"^\s*\+\s*(torch|tensorflow|jaxlib|nvidia-[\w-]+|vllm)==", re.M)
PYTHONS = ["3.12", "3.13", "3.11", "3.10", "3.14"]


def sh(*cmd, check=False):
    p = subprocess.run(cmd, capture_output=True, text=True)
    if check and p.returncode:
        sys.exit(f"FAILED {' '.join(cmd)}\n{p.stderr[-3000:]}")
    return p


def plans():
    """Install commands to try, most complete first."""
    data = {}
    if os.path.exists("pyproject.toml"):
        with open("pyproject.toml", "rb") as f:
            data = tomllib.load(f)
    extras = [e for e in data.get("project", {}).get("optional-dependencies", {}) if TEST_NAMES.match(e)]
    groups = [g for g in data.get("dependency-groups", {}) if TEST_NAMES.match(g)]
    poetry = data.get("tool", {}).get("poetry", {})
    poetry_deps = []
    for name, group in poetry.get("group", {}).items():
        if TEST_NAMES.match(name):
            poetry_deps += [d for d in group.get("dependencies", {}) if d.lower() != "python"]
    poetry_deps += [d for d in poetry.get("dev-dependencies", {}) if d.lower() != "python"]
    reqs = [r for r in sorted(glob.glob("*requirements*.txt") + glob.glob("requirements/*.txt") + glob.glob("tests/requirements*.txt"))
            if re.search(r"test|dev", r, re.I)]
    installable = os.path.exists("setup.py") or "project" in data or "poetry" in data.get("tool", {}) or "build-system" in data
    target = ["-e", f".[{','.join(extras)}]" if extras else "."] if installable else []
    base_reqs = [] if installable else [r for r in ["requirements.txt"] if os.path.exists(r)]
    group_args = [a for g in groups for a in ("--group", g)]
    req_args = [a for r in base_reqs + reqs for a in ("-r", r)]
    # Apps are often not installable as packages: install only what they depend on.
    deps_only = ["-r", "pyproject.toml", *[a for e in extras for a in ("--extra", e)]] if "project" in data else []
    out = [target + group_args + req_args + poetry_deps, target + group_args + poetry_deps, target + req_args, target,
           deps_only + group_args + req_args, deps_only, ["-e", "."] if installable else []]
    seen, unique = set(), []
    for p in out:
        if tuple(p) not in seen:
            seen.add(tuple(p))
            unique.append(p)
    return unique


def main():
    os.chdir(sys.argv[1])
    errors = []
    for args in plans():
        for py in PYTHONS:
            sh("uv", "venv", "--clear", "--python", py, "/work/venv", check=True)
            cmd = ["uv", "pip", "install", "--python", "/work/venv/bin/python", *args, "pytest"]
            dry = sh(*cmd, "--dry-run")
            if HEAVY.search(dry.stderr):
                sys.exit("HEAVY: needs a deep-learning framework")
            p = dry if dry.returncode else sh(*cmd)
            if p.returncode == 0:
                break
            errors.append(f"[{py}] {' '.join(args)}: {p.stderr[-600:]}")
            if not re.search(r"requires-python|does not satisfy Python|Python[>=<]", p.stderr):
                break
        if p.returncode == 0:
            break
    else:
        sys.exit("INSTALL FAILED\n" + "\n---\n".join(errors[-3:]))
    has = lambda m: sh("/work/venv/bin/python", "-c", f"import {m}").returncode == 0
    flags = ["-p", "no:cacheprovider"] + (["-n0"] if has("xdist") else []) + (["--no-cov"] if has("pytest_cov") else [])
    if has("pytest_randomly"):
        flags += ["-p", "no:randomly"]
    json.dump({"pytest_flags": flags, "python": py, "install": args}, open("/work/meta.json", "w"))
    print("INSTALLED", py, " ".join(args))


if __name__ == "__main__":
    main()
