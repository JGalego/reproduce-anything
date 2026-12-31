"""Keyword Args descriptions should reach the tool schema."""

from fastmcp import Client, FastMCP


async def test_keyword_args_description_in_tool_schema():
    mcp = FastMCP("test")

    @mcp.tool
    def search(query: str, *, limit: int = 10) -> list[str]:
        """Search the catalog.

        Args:
            query: Text to search for.

        Keyword Args:
            limit: Maximum number of results.
        """
        return [query] * limit

    async with Client(mcp) as client:
        tools = await client.list_tools()

    properties = tools[0].input_schema["properties"]
    assert properties["query"].get("description") == "Text to search for."
    assert properties["limit"].get("description") == "Maximum number of results."
