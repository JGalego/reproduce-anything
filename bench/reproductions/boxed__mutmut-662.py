import subprocess
import sys
from pathlib import Path


def test_forkserver_shows_pytest_output_when_stats_run_fails(tmp_path: Path):
    (tmp_path / "mylib").mkdir()
    (tmp_path / "mylib" / "__init__.py").touch()
    (tmp_path / "mylib" / "core.py").write_text("def double(x):\n    return x * 2\n")
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_core.py").write_text(
        "from mylib.core import double\n\n\n"
        "def test_double():\n"
        '    assert double(2) == 5, "this is the failure message"\n'
    )
    (tmp_path / "pyproject.toml").write_text(
        '[tool.mutmut]\nsource_paths = ["mylib/"]\nprocess_isolation = "forkserver"\n'
    )

    # A subprocess, because mutmut writes to sys.__stdout__ and forks.
    result = subprocess.run(
        [sys.executable, "-m", "mutmut", "run"],
        cwd=tmp_path,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        encoding="utf-8",
        timeout=60,
    )

    assert result.returncode == 1, result.stdout
    assert "failed to collect stats" in result.stdout
    assert "this is the failure message" in result.stdout
