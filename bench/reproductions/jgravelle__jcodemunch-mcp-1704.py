"""A trailing comma in a parameter list must not add a parameter."""

from jcodemunch_mcp.tools.get_file_outline import get_file_outline
from jcodemunch_mcp.tools.get_symbol_complexity import get_symbol_complexity
from jcodemunch_mcp.tools.index_folder import index_folder

SOURCE = """\
export function sample(
  request: string,
): number {
  return request.length;
}
export function control(
  request: string
): number {
  return request.length;
}
"""


def test_typescript_trailing_comma_does_not_inflate_param_count(tmp_path):
    root = tmp_path / "source"
    root.mkdir()
    (root / "sample.ts").write_text(SOURCE, encoding="utf-8")
    store = str(tmp_path / "store")
    indexed = index_folder(
        str(root),
        storage_path=store,
        identity_mode="local",
        use_ai_summaries=False,
        context_providers=False,
    )
    assert indexed["success"] is True

    outline = get_file_outline(indexed["repo"], "sample.ts", storage_path=store)
    counts = {
        row["name"]: get_symbol_complexity(
            indexed["repo"], row["id"], storage_path=store
        )["param_count"]
        for row in outline["symbols"]
    }

    assert counts == {"sample": 1, "control": 1}
