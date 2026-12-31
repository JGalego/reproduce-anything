"""Docker sandbox. Building has network access; everything after that does not."""
from __future__ import annotations

import json
import os
import subprocess
import tempfile
import uuid
from pathlib import Path

BASE_IMAGE = "ghcr.io/astral-sh/uv:python3.12-bookworm"
LOCKDOWN = ["--cap-drop", "ALL", "--security-opt", "no-new-privileges", "--user", "1000:1000",
            "--memory", "1g", "--memory-swap", "1g", "--cpus", "2", "--pids-limit", "512"]
ENV = ["-e", "HOME=/work/home", "-e", "PATH=/work/venv/bin:/usr/local/bin:/usr/bin:/bin",
       "-e", "VIRTUAL_ENV=/work/venv", "-e", "PYTHONDONTWRITEBYTECODE=1", "-e", "CI=1"]


class SandboxError(RuntimeError):
    pass


def docker(*args, input=None, timeout=60, check=True) -> subprocess.CompletedProcess:
    p = subprocess.run(["docker", *args], input=input, capture_output=True, text=True, errors="replace", timeout=timeout)
    if check and p.returncode:
        raise SandboxError(f"docker {args[0]} failed: {(p.stderr or p.stdout)[-3000:]}")
    return p


def checkout(source: str, commit: str, dest: Path) -> None:
    """Fetch exactly one commit, so later history (and any fix) never enters the sandbox."""
    if Path(source).exists():
        source = Path(source).resolve().as_uri()
    env = os.environ | {"GIT_TERMINAL_PROMPT": "0", "GIT_CONFIG_COUNT": "1",
                        "GIT_CONFIG_KEY_0": "uploadpack.allowAnySHA1InWant", "GIT_CONFIG_VALUE_0": "true"}
    for cmd in (["init", "-q"], ["fetch", "-q", "--depth", "1", "--no-tags", source, commit],
                ["-c", "advice.detachedHead=false", "checkout", "-q", "FETCH_HEAD"]):
        p = subprocess.run(["git", "-C", str(dest), *cmd], capture_output=True, text=True, env=env, timeout=180)
        if p.returncode:
            raise SandboxError(f"git {cmd[0]} failed: {p.stderr[-1000:]}")
    (dest / ".git" / "FETCH_HEAD").unlink(missing_ok=True)


def build(source: str, commit: str, image: str, project: str = ".", before: str | None = None,
          cache_volume: str | None = None, timeout: int = 300) -> str:
    """Install the project at `commit` into a new image. `before` pins dependencies to that date."""
    name = f"repro-build-{uuid.uuid4().hex[:10]}"
    script = Path(__file__).with_name("install_project.py").read_text()
    extra = ["-e", f"UV_EXCLUDE_NEWER={before}"] if before else []
    if cache_volume:
        extra += ["-v", f"{cache_volume}:/cache", "-e", "UV_CACHE_DIR=/cache", "-e", "UV_LINK_MODE=copy"]
    try:
        with tempfile.TemporaryDirectory() as tmp:
            checkout(source, commit, Path(tmp))
            docker("run", "-d", "--name", name, "--memory", "2g", "--cpus", "2", *ENV, *extra,
                   "-e", "UV_PYTHON_INSTALL_DIR=/work/python", BASE_IMAGE, "sleep", str(timeout + 60), timeout=300)
            docker("exec", name, "mkdir", "-p", "/work/home", "/work/repo")
            docker("cp", f"{tmp}/.", f"{name}:/work/repo", timeout=120)
        docker("exec", name, "sh", "-c", "chown -R 1000:1000 /work; chown 1000:1000 /cache 2>/dev/null; true", timeout=120)
        p = docker("exec", "-i", "--user", "1000:1000", name, "timeout", str(timeout), "python3", "-I", "-",
                   f"/work/repo/{project}", input=script, timeout=timeout + 30, check=False)
        if p.returncode:
            raise SandboxError((p.stderr or p.stdout or "install timed out").strip()[-3000:])
        docker("commit", name, image, timeout=300)
        return p.stdout.strip()
    finally:
        docker("rm", "-f", name, check=False)


class Sandbox:
    """A throwaway container with no network."""

    def __init__(self, image: str, project: str = "."):
        self.root = "/work/repo" if project in (".", "") else f"/work/repo/{project}"
        self.name = f"repro-{uuid.uuid4().hex[:10]}"
        docker("run", "-d", "--rm", "--init", "--name", self.name, "--network", "none", *LOCKDOWN, *ENV, "-w", self.root,
               image, "sleep", "3600")
        self.meta = json.loads(self.run("cat /work/meta.json")[1])

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        docker("rm", "-f", self.name, check=False)

    def run(self, command: str, timeout: int = 60) -> tuple[int, str]:
        p = docker("exec", self.name, "timeout", "-k", "5", str(timeout), "bash", "-c", command + "\n", timeout=timeout + 30, check=False)
        return p.returncode, p.stdout + p.stderr

    def write(self, path: str, content: str) -> None:
        docker("exec", "-i", self.name, "sh", "-c", 'mkdir -p "$(dirname "$1")" && cat > "$1"', "sh", path, input=content)

    def exists(self, path: str) -> bool:
        return docker("exec", self.name, "test", "-e", path, check=False).returncode == 0

    def pytest(self, targets: list[str], timeout: int = 120) -> tuple[str, str | None]:
        """Run pytest once. Returns its output and the JUnit XML, or None if it never finished."""
        import shlex
        self.run("rm -f /tmp/junit.xml")
        cmd = ["python", "-m", "pytest", *self.meta["pytest_flags"], "-q", "--tb=short", "--junitxml=/tmp/junit.xml", *targets]
        _, out = self.run(shlex.join(cmd), timeout)
        code, xml = self.run("cat /tmp/junit.xml")
        return out, xml if code == 0 else None
