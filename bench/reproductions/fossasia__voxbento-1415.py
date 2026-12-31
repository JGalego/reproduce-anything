"""ElevenLabs detects the spoken language itself when the room has none set."""

import asyncio
import json
from urllib.parse import parse_qs, urlsplit

import pytest
import websockets

from portal.live_demo import AudioPipe
from portal.transcription.providers import elevenlabs
from portal.transcription.providers.base import ProviderConfig


class _Socket:
    async def __aenter__(self):
        return self

    async def __aexit__(self, *_):
        return False

    async def send(self, _):
        pass

    async def recv(self):
        return json.dumps({"message_type": "session_started"})

    def __aiter__(self):
        return self

    async def __anext__(self):
        await asyncio.Future()


@pytest.mark.anyio
async def test_unset_language_is_left_out_of_the_realtime_url(monkeypatch):
    urls = []

    def connect(url, **_):
        urls.append(url)
        return _Socket()

    monkeypatch.setattr(websockets, "connect", connect)
    monkeypatch.setattr(elevenlabs, "FINAL_TRANSCRIPT_TIMEOUT_SECONDS", 0.01)
    pipe = AudioPipe()
    pipe.write(b"\x01\x01" * 3000)
    pipe.close()

    async def broadcast(*_):
        pass

    # The worker passes an empty language when the room's spoken language is not set.
    await asyncio.wait_for(
        elevenlabs.ElevenLabsProvider().run_stream(
            pipe, "", "scribe_v2_realtime", ProviderConfig("key"), broadcast, "booth"
        ),
        5,
    )

    assert urls
    query = parse_qs(urlsplit(urls[0]).query, keep_blank_values=True)
    assert query["model_id"] == ["scribe_v2_realtime"]
    assert "language_code" not in query
