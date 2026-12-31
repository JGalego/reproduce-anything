"""An empty mention must respect the additional LLM wake prefix."""

import asyncio
import copy
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from astrbot.builtin_stars.astrbot.main import Main
from astrbot.core.config.default import DEFAULT_CONFIG
from astrbot.core.message.components import At
from astrbot.core.pipeline.process_stage import stage as processing
from astrbot.core.pipeline.process_stage.method.agent_request import (
    AgentRequestSubStage,
)
from astrbot.core.platform.astr_message_event import AstrMessageEvent
from astrbot.core.platform.astrbot_message import AstrBotMessage, MessageMember
from astrbot.core.platform.message_type import MessageType
from astrbot.core.platform.platform_metadata import PlatformMetadata
from astrbot.core.provider.func_tool_manager import FunctionToolManager
from astrbot.core.utils import session_waiter as waiting


@pytest.mark.asyncio
async def test_empty_mention_does_not_bypass_llm_wake_prefix(monkeypatch):
    """A bare mention lacks the LLM wake prefix, so no agent turn may start."""
    for module in (waiting, processing):
        monkeypatch.setattr(module, "USER_SESSIONS", {})
        monkeypatch.setattr(module, "FILTERS", [])
    config = copy.deepcopy(DEFAULT_CONFIG)
    config["platform_settings"]["empty_mention_waiting"] = True
    config["provider_settings"]["wake_prefix"] = "chat"
    context = SimpleNamespace(
        get_config=lambda **_: config,
        get_locale=AsyncMock(return_value="zh-CN"),
        get_event_queue=asyncio.Queue,
        get_llm_tool_manager=FunctionToolManager,
        conversation_manager=SimpleNamespace(
            get_curr_conversation_id=AsyncMock(return_value="conversation"),
            get_conversation=AsyncMock(return_value=None),
        ),
    )
    main = Main.__new__(Main)
    main.context = context
    main.group_chat_context = None

    # Stand in for the model runtime; admission checks before it stay real.
    turn_started = asyncio.Event()

    async def open_session(*args, **kwargs):
        turn_started.set()
        await asyncio.Event().wait()

    runtime = SimpleNamespace(active_turn=lambda _: None, open_session=open_session)
    ctx = SimpleNamespace(
        astrbot_config=config,
        plugin_manager=SimpleNamespace(context=context),
        agent_runtimes={"astrbot": runtime},
    )
    process = processing.ProcessStage()
    process.ctx = ctx
    process.star_request_sub_stage = SimpleNamespace(process=main.handle_empty_mention)
    process.agent_sub_stage = AgentRequestSubStage()
    await process.agent_sub_stage.initialize(ctx)

    message = AstrBotMessage()
    message.type = MessageType.GROUP_MESSAGE
    message.self_id = "bot"
    message.sender = MessageMember(user_id="sender", nickname="Sender")
    message.message = [At(qq="bot")]
    event = AstrMessageEvent(
        "",
        message,
        PlatformMetadata(id="test", name="aiocqhttp", description="Test"),
        "group",
    )
    event.is_wake = event.is_at_or_wake_command = True
    event.set_extra("activated_handlers", [main.handle_empty_mention])

    async def run():
        async for _ in process.process(event):
            pass

    # The handler may legitimately keep waiting for the follow-up message.
    processing_task = asyncio.create_task(run())
    started_task = asyncio.create_task(turn_started.wait())
    tasks = (processing_task, started_task)
    try:
        await asyncio.wait(tasks, timeout=2, return_when=asyncio.FIRST_COMPLETED)
        if processing_task.done():
            await processing_task
        assert not turn_started.is_set(), (
            "an empty mention started an LLM turn without the LLM wake prefix"
        )
    finally:
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
