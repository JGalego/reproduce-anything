"""Decides whether a test counts as a reproduction. No model output is trusted here."""
from __future__ import annotations

import posixpath
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field

RUNS = 5
SETUP_ERRORS = {"ImportError", "ModuleNotFoundError", "SyntaxError", "IndentationError", "NameError", "FileNotFoundError"}


@dataclass
class Case:
    name: str
    status: str  # passed | failed | error | skipped
    exception: str = ""
    text: str = ""


@dataclass
class Verdict:
    ok: bool
    reason: str
    output: str = ""
    exceptions: list[str] = field(default_factory=list)


def parse_junit(xml: str) -> list[Case]:
    cases = []
    for tc in ET.fromstring(xml).iter("testcase"):
        name = f"{tc.get('classname', '')}::{tc.get('name', '')}"
        for tag, status in (("error", "error"), ("failure", "failed"), ("skipped", "skipped")):
            node = tc.find(tag)
            if node is not None:
                msg = node.get("message") or ""
                cases.append(Case(name, status, exception_name(msg, node.text or ""), f"{msg}\n{node.text or ''}"))
                break
        else:
            cases.append(Case(name, "passed"))
    return cases


def exception_name(message: str, text: str) -> str:
    """`ValueError: bad` -> ValueError; bare `assert x == y` -> AssertionError."""
    first = message.strip().splitlines()[0] if message.strip() else ""
    m = re.match(r"([A-Za-z_][\w.]*)(?::|$)", first)
    if m and not first.startswith("assert"):
        return m.group(1).split(".")[-1]
    if first.startswith("assert") or "AssertionError" in text or re.search(r"^E\s+assert ", text, re.M):
        return "AssertionError"
    return first[:60]


def squash(s: str) -> str:
    return re.sub(r"[\s`*>]+", " ", s).strip().lower()


def check_path(path: str) -> str | None:
    clean = posixpath.normpath(path)
    if clean.startswith(("/", "..")):
        return "path must be relative to the project root"
    if not re.fullmatch(r"test_\w+\.py|\w+_test\.py", posixpath.basename(clean)):
        return "file name must look like test_something.py"
    return None


def check_quote(quote: str, report: str) -> str | None:
    if len(squash(quote)) < 8:
        return "symptom_quote is too short to identify the bug"
    if squash(quote) not in squash(report):
        return "symptom_quote does not appear in the report; copy it word for word"
    return None


def check_run(cases: list[Case] | None, report: str) -> str | None:
    """Why a single run on the broken code does not count, or None if it does."""
    if cases is None:
        return "pytest did not finish (hang, crash or timeout); put a time limit inside the test"
    if len(cases) != 1:
        return f"expected exactly one test, pytest reported {len(cases)}"
    case = cases[0]
    if case.status == "passed":
        return "the test passes on the broken code, so it does not show the bug"
    if case.status != "failed":
        return f"the test did not run ({case.status}): {case.text.strip()[:300]}"
    if case.exception in SETUP_ERRORS and case.exception.lower() not in report.lower():
        return f"it fails with {case.exception}, which the report does not mention; that looks like a broken test"
    return None


def check(make_sandbox, path: str, code: str, quote: str, report: str, runs: int = RUNS) -> Verdict:
    """Run the test `runs` times on a clean copy of the broken code."""
    for problem in (check_path(path), check_quote(quote, report)):
        if problem:
            return Verdict(False, problem)
    with make_sandbox() as box:
        if box.exists(path):
            return Verdict(False, f"{path} already exists; add a new file instead")
        box.write(path, code)
        seen, out = [], ""
        for i in range(runs):
            out, xml = box.pytest([path])
            cases = parse_junit(xml) if xml else None
            problem = check_run(cases, report)
            if problem:
                return Verdict(False, f"run {i + 1} of {runs}: {problem}", out, seen)
            seen.append(cases[0].exception)
        if len(set(seen)) > 1:
            return Verdict(False, f"it fails differently from run to run: {sorted(set(seen))}", out, seen)
        return Verdict(True, f"failed {runs} of {runs} runs with {seen[0]}", out, seen)


def check_fix(make_sandbox, path: str, code: str, patch: str, runs: int = 3) -> Verdict:
    """With the fix applied, the same test must pass every time."""
    with make_sandbox() as box:
        box.write("/tmp/fix.patch", patch)
        rc, out = box.run("cd /work/repo && git apply --whitespace=nowarn /tmp/fix.patch")
        if rc:
            return Verdict(False, "could not apply the fix", out)
        box.write(path, code)
        for i in range(runs):
            out, xml = box.pytest([path])
            cases = parse_junit(xml) if xml else []
            if len(cases) != 1 or cases[0].status != "passed":
                return Verdict(False, f"still fails with the fix applied (run {i + 1} of {runs})", out)
        return Verdict(True, f"passed {runs} of {runs} runs with the fix", out)
