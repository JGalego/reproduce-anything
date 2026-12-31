import os
import subprocess
import sys


def test_cli_starts_with_non_integer_verbose_env():
    result = subprocess.run(
        [sys.executable, "-m", "tkdesigner.cli", "--help"],
        env={**os.environ, "TKDESIGNER_VERBOSE": "true"},
        capture_output=True,
        text=True,
    )

    assert result.returncode == 0, result.stderr
    assert "usage:" in result.stdout
