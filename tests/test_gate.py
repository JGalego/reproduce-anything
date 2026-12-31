from reproduce_anything import gate

REPORT = "Calling `parse('')` raises **IndexError: list index out of range**\ninstead of returning an empty list."


def junit(*cases):
    return "<testsuites><testsuite>" + "".join(f'<testcase classname="t" name="n{i}">{c}</testcase>' for i, c in enumerate(cases)) + "</testsuite></testsuites>"


def fail(msg, text=""):
    return f'<failure message="{msg}">{text}</failure>'


def test_a_real_failure_counts():
    assert gate.check_run(gate.parse_junit(junit(fail("IndexError: list index out of range"))), REPORT) is None


def test_passing_test_is_rejected():
    assert "passes on the broken code" in gate.check_run(gate.parse_junit(junit("")), REPORT)


def test_collection_error_is_rejected():
    assert "did not run" in gate.check_run(gate.parse_junit(junit('<error message="collection failure">x</error>')), REPORT)


def test_import_error_is_rejected_unless_reported():
    cases = gate.parse_junit(junit(fail("ModuleNotFoundError: No module named 'x'")))
    assert "broken test" in gate.check_run(cases, REPORT)
    assert gate.check_run(cases, "It crashes with ModuleNotFoundError") is None


def test_more_than_one_test_is_rejected():
    assert "exactly one test" in gate.check_run(gate.parse_junit(junit("", fail("ValueError: x"))), REPORT)


def test_hang_is_rejected():
    assert "did not finish" in gate.check_run(None, REPORT)


def test_exception_names():
    assert gate.exception_name("a.b.CustomError: boom", "") == "CustomError"
    assert gate.exception_name("assert 1 == 2", "") == "AssertionError"
    assert gate.exception_name("AssertionError: nope\nassert 1 == 2", "") == "AssertionError"


def test_quote_ignores_markdown_and_whitespace_but_not_invention():
    assert gate.check_quote("raises IndexError: list index out of range instead of", REPORT) is None
    assert "does not appear" in gate.check_quote("raises KeyError: missing", REPORT)
    assert "too short" in gate.check_quote("error", REPORT)


def test_paths():
    assert gate.check_path("tests/test_repro.py") is None
    assert gate.check_path("../test_x.py") and gate.check_path("/tmp/test_x.py") and gate.check_path("conftest.py")


class FakeBox:
    def __init__(self, results, existing=()):
        self.results, self.existing = iter(results), existing
    def __enter__(self): return self
    def __exit__(self, *a): pass
    def exists(self, p): return p in self.existing
    def write(self, p, c): pass
    def pytest(self, t): return "out", next(self.results)


def run(results, **kw):
    return gate.check(lambda: FakeBox(results, **kw), "tests/test_r.py", "code", "IndexError: list index", REPORT)


def test_flaky_failure_is_rejected():
    boom = junit(fail("IndexError: x"))
    assert run([boom] * 5).ok
    assert "run 3 of 5" in run([boom, boom, junit(""), boom, boom]).reason
    assert "differently" in run([boom] * 4 + [junit(fail("ValueError: y"))]).reason


def test_existing_file_is_not_overwritten():
    assert "already exists" in run([], existing=("tests/test_r.py",)).reason
