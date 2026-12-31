import pytest


@pytest.mark.usefixtures("repository")
def test_lock_skips_dependency_with_unsatisfiable_marker(project, pdm):
    project.pyproject.metadata["dependencies"] = [
        "requests",
        "does-not-exist==1.0.0; sys_platform == 'win32' and sys_platform == 'linux'",
    ]
    project.pyproject.write()

    pdm(["lock"], obj=project, strict=True)

    locked = {package["name"] for package in project.lockfile["package"]}
    assert "requests" in locked
    assert "does-not-exist" not in locked
