"""Pure-prompt + parse tests for inspect_affordances."""
import json
from unittest.mock import MagicMock

import pytest

from inspector import llm


def _stub(text: str):
    c = MagicMock()
    choice = MagicMock()
    choice.message.content = text
    resp = MagicMock()
    resp.choices = [choice]
    c.chat.completions.create.return_value = resp
    return c


def _captured(client):
    return client.chat.completions.create.call_args.kwargs


def test_returns_list_directly():
    client = _stub('[{"action": "strike"}, {"action": "block"}]')
    out = llm.inspect_affordances(client=client, model="m", obj="a sword")
    assert out == [{"action": "strike"}, {"action": "block"}]


def test_unwraps_affordances_wrapper():
    """Models occasionally return {"affordances": [...]}; unwrap it."""
    client = _stub('{"affordances": [{"action": "swing"}]}')
    out = llm.inspect_affordances(client=client, model="m", obj="a sword")
    assert out == [{"action": "swing"}]


def test_tolerates_json_fences():
    client = _stub('```json\n[{"action": "swing"}]\n```')
    out = llm.inspect_affordances(client=client, model="m", obj="a sword")
    assert out == [{"action": "swing"}]


def test_raises_on_invalid_json():
    client = _stub("not json at all")
    with pytest.raises(llm.InspectError):
        llm.inspect_affordances(client=client, model="m", obj="a sword")


def test_raises_on_non_list_payload():
    client = _stub('{"oops": "this is a dict, not a list"}')
    with pytest.raises(llm.InspectError):
        llm.inspect_affordances(client=client, model="m", obj="a sword")


def test_prompt_includes_perspective_and_context():
    client = _stub("[]")
    llm.inspect_affordances(
        client=client, model="m", obj="a coil of rope",
        world_facts="The Sword Coast of Faerûn.",
        perspective="a half-elf bounty hunter",
        context="alone in the woods, dusk",
    )
    system = _captured(client)["messages"][0]["content"]
    assert "Sword Coast of Faerûn" in system
    assert "half-elf bounty hunter" in system
    assert "alone in the woods, dusk" in system


def test_user_message_is_obj_only():
    client = _stub("[]")
    llm.inspect_affordances(client=client, model="m", obj="a coil of rope")
    user = _captured(client)["messages"][1]["content"]
    assert user == "a coil of rope"
