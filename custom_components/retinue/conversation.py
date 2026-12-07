"""Home Assistant conversation entity with native intent preference and streaming."""

from contextlib import aclosing
from time import perf_counter
from typing import Literal
from uuid import uuid4

from homeassistant.components import conversation
from homeassistant.core import HomeAssistant
from homeassistant.helpers import intent
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import RetinueEntry
from .bridge import entity_area
from .client import RetinueError
from .const import CONF_PREFER_LOCAL


async def async_setup_entry(
    hass: HomeAssistant, entry: RetinueEntry, async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([RetinueConversation(entry)])


def history(chat_log: conversation.ChatLog, agent_id: str) -> list[dict[str, str]]:
    messages = chat_log.content[-17:-1]
    pairs = [
        [{"role": "user", "content": previous.content[-2048:]},
         {"role": "assistant", "content": reply.content[:2048]}]
        for previous, reply in zip(messages, messages[1:])
        if previous.role == "user" and previous.content
        and reply.role == "assistant" and reply.agent_id == agent_id and reply.content
    ]
    return [message for pair in pairs[-4:] for message in pair]


class RetinueConversation(conversation.ConversationEntity):
    _attr_supports_streaming = True

    def __init__(self, entry: RetinueEntry) -> None:
        self.entry = entry
        self._attr_unique_id = entry.entry_id
        self._attr_name = entry.title

    @property
    def supported_languages(self) -> Literal["*"]:
        return "*"

    async def _async_handle_message(
        self, user_input: conversation.ConversationInput, chat_log: conversation.ChatLog,
    ) -> conversation.ConversationResult:
        language = user_input.language or self.hass.config.language
        if self.entry.options.get(CONF_PREFER_LOCAL, True):
            local = await conversation.async_handle_sentence_triggers(self.hass, user_input, chat_log)
            if local is not None:
                response = intent.IntentResponse(language)
                response.async_set_speech(local)
            else:
                response = await conversation.async_handle_intents(self.hass, user_input, chat_log)
            if response is not None:
                chat_log.async_add_assistant_content_without_tools(conversation.AssistantContent(
                    agent_id=conversation.HOME_ASSISTANT_AGENT,
                    content=response.speech.get("plain", {}).get("speech", ""),
                ))
                return conversation.ConversationResult(response=response, conversation_id=chat_log.conversation_id)

        payload = {
            "text": user_input.text, "turn_id": str(uuid4()), "conversation_id": chat_log.conversation_id,
            "language": language, "agent_id": self.entity_id, "assistant_id": self.entry.runtime_data.assistant_id,
            "device_id": user_input.device_id, "satellite_id": user_input.satellite_id,
            "area_id": entity_area(self.hass, user_input.satellite_id, user_input.device_id),
            "user_id": user_input.context.user_id, "history": history(chat_log, self.entity_id),
        }
        parts: list[str] = []
        final: dict = {}

        async def deltas():
            async with aclosing(self.entry.runtime_data.client.events(payload)) as events:
                async for kind, data in events:
                    if kind == "error":
                        raise RetinueError("The Retinue model could not finish the reply")
                    if kind == "done":
                        if data.get("turn_id") != payload["turn_id"]:
                            raise RetinueError("Invalid Retinue reply")
                        final.update(data)
                        if data.get("silent") is True and not parts:
                            yield {"role": "assistant", "content": ""}
                        return
                    if kind == "delta" and isinstance(part := data.get("text"), str) and part:
                        if not parts:
                            yield {"role": "assistant"}
                        parts.append(part)
                        yield {"content": part}

        started = perf_counter()
        response = intent.IntentResponse(language)
        try:
            async with aclosing(deltas()) as stream:
                async for _ in chat_log.async_add_delta_content_stream(self.entity_id, stream):
                    pass
            if not final or (not parts and final.get("silent") is not True):
                raise RetinueError("Retinue returned no reply")
            response.async_set_speech("" if final.get("silent") is True else "".join(parts))
        except RetinueError as error:
            response.async_set_error(intent.IntentResponseErrorCode.UNKNOWN, str(error))
        finally:
            self.entry.runtime_data.record_turn(self.hass, self.entry.entry_id, started)
        return conversation.ConversationResult(
            response=response, conversation_id=chat_log.conversation_id,
            continue_conversation=response.error_code is None and final.get("continue_conversation") is True,
        )
