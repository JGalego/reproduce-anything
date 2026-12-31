from __future__ import annotations

from textwrap import dedent
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pathlib import Path

    from conftest import MakeApp


def test_wrapped_property_getter_resolves_names_of_its_own_module(tmp_path: Path, make_app: MakeApp) -> None:
    sources = {
        "conf.py": """
            import sys
            from pathlib import Path

            sys.path.insert(0, str(Path(__file__).parent))
            extensions = ["sphinx.ext.autodoc", "sphinx_autodoc_typehints"]
            nitpicky = True
        """,
        "wrapped_getter_other.py": '''
            class Other:
                """Another class."""
        ''',
        "wrapped_getter_deco.py": """
            import functools


            def wrapped(func):
                @functools.wraps(func)
                def wrapper(*args, **kwargs):
                    return func(*args, **kwargs)

                return wrapper
        """,
        "wrapped_getter_mod.py": '''
            from __future__ import annotations

            from wrapped_getter_deco import wrapped
            from wrapped_getter_other import Other


            class Thing:
                """A thing."""

                @property
                @wrapped
                def other(self) -> list[Other]:
                    """The other things."""
                    return []
        ''',
        "index.rst": """
            repro
            =====

            .. autoclass:: wrapped_getter_mod.Thing
               :members:

            .. autoclass:: wrapped_getter_other.Other
        """,
    }
    (srcdir := tmp_path / "docs").mkdir()
    for name, source in sources.items():
        (srcdir / name).write_text(dedent(source).lstrip())

    app = make_app("html", srcdir=srcdir, freshenv=True)
    app.build()

    assert "reference target not found: Other" not in app.warning.getvalue()
