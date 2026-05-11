"""Affordance-extraction LLM helper.

The prompt is shaped around the embodied-agent affordance schema (see
README). The model is asked to return raw JSON; we parse and validate
minimally before returning.
"""
from __future__ import annotations

import json
from typing import Any

from openai import OpenAI

SYSTEM_TEMPLATE = """\
You are an embodied agent analyzing a scene to extract affordances.
The scene is set in the narrative context of {world_facts}.
The specific context in which we are analyzing the object is {context}.
Given the following description of an object or environment, identify all
plausible affordances and the affordances of possible combinations of
elements in terms of:
- Possible actions (what can be done with it / in it)
- Required capabilities (what an agent must be able to do to perform each action)
- Constraints and preconditions (physical, social, legal, cultural, or contextual)
- Risks and side-effects
- Hidden or non-obvious affordances (emergent, improvised, or misuse cases)
Represent the result as a structured list of affordances, each with:
- applies_to
- combination_of
- action
- target
- required_capabilities
- preconditions
- constraints
- expected_outcome
- possible_failure_modes
- confidence_level (high / medium / low)
Analyze from the following perspective: {perspective}
Do not describe the object again. Only reason about what it affords.
The response MUST be directly in RAW JSON format.
"""


class InspectError(RuntimeError):
    """Raised when the model returns something we can't parse as affordances."""


def inspect_affordances(
    *,
    client: OpenAI,
    model: str,
    obj: str,
    world_facts: str = "",
    perspective: str = "Human adult",
    context: str = "generic",
    temperature: float = 0.7,
) -> list[dict[str, Any]]:
    """Return the affordance list for ``obj``.

    Raises ``InspectError`` if the model returns invalid / non-JSON content.
    """
    system_prompt = SYSTEM_TEMPLATE.format(
        world_facts=world_facts or "(unspecified)",
        perspective=perspective,
        context=context,
    )
    resp = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": obj},
        ],
        temperature=temperature,
    )
    raw = (resp.choices[0].message.content or "").strip()
    # Tolerate fenced JSON blocks the model occasionally emits.
    cleaned = raw.replace("```json", "").replace("```", "").strip()
    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        raise InspectError(f"model returned non-JSON: {exc}; raw={raw[:200]!r}") from exc

    if isinstance(parsed, dict) and "affordances" in parsed:
        parsed = parsed["affordances"]
    if not isinstance(parsed, list):
        raise InspectError(f"affordances must be a list, got {type(parsed).__name__}")
    return parsed
