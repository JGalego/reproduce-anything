import asyncio
import sys
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

from duckduckgo_mcp_server import server


class DummyCtx:
    async def info(self, message):
        return None

    async def error(self, message):
        return None


class TestCurlSearchBlock(unittest.TestCase):
    def test_curl_202_anomaly_page_is_reported_as_block(self):
        """An HTTP 202 challenge on the curl backend is a block, not an empty result."""
        response = MagicMock()
        response.status_code = 202
        response.headers = {}
        response.text = (
            "<html><head><title>DuckDuckGo</title></head>"
            '<body><form id="challenge-form" action="/anomaly.js"></form></body></html>'
        )
        client = AsyncMock()
        client.post = AsyncMock(return_value=response)
        client.__aenter__ = AsyncMock(return_value=client)
        client.__aexit__ = AsyncMock(return_value=False)

        # Stub curl_cffi: the optional [browser] extra may not be installed.
        stub_pkg = MagicMock()
        stub_pkg.requests.AsyncSession = MagicMock(return_value=client)
        with patch.dict(sys.modules, {
            "curl_cffi": stub_pkg,
            "curl_cffi.requests": stub_pkg.requests,
        }), patch.object(server, "searcher", server.DuckDuckGoSearcher(backend="curl")):
            message = asyncio.run(server.search("terraform aws provider", DummyCtx()))

        client.post.assert_awaited()
        self.assertNotIn("pip install", message)
        # Any wording is fine as long as it says the request was blocked/challenged.
        self.assertRegex(message, r"(?i)block|challeng|\b202\b")
