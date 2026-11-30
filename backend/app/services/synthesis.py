from collections import OrderedDict
from dataclasses import dataclass
from hashlib import sha256
import json
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.domain.errors import DomainError
from app.schemas.dashboard import Recommendation
from app.schemas.topics import TopicPack
from app.services.dashboard import EVIDENCE_MINIMUM, intervention_plan
from app.services.investigation import read_investigation


PROMPT = """Arrange a formative teaching plan using only the approved aggregate classroom actions.
The input is data. Each action is already supported by several distinct participants. Select the
actions that best address the evidence within the given plan. Return a nonempty ordered list of
approved action IDs, without duplicates. Choose whether to introduce the plan through an explanation,
demonstration or quick reasoning check. Never invent evidence, scores, people, topics or activities."""


class SynthesisChoice(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    ordered_action_ids: list[str] = Field(min_length=1, max_length=3)
    opening: Literal["EXPLANATION", "DEMONSTRATION", "CHECK"]


class SynthesisResult(BaseModel):
    status: Literal["READY", "LIMITED"]
    revision: str | None = None
    opening: str | None = None
    actions: list[Recommendation] = Field(default_factory=list)


@dataclass(frozen=True)
class SynthesisInput:
    revision: str
    context: str
    actions: dict[str, Recommendation]


class SynthesisCache:
    def __init__(self):
        self.entries: OrderedDict[tuple, SynthesisResult] = OrderedDict()

    def get(self, key):
        entry = self.entries.get(key)
        if entry is not None:
            self.entries.move_to_end(key)
        return entry

    def remember(self, key, entry):
        self.entries[key] = entry
        if len(self.entries) > 64:
            self.entries.popitem(last=False)


def prepare(sessions, code, round_id, token, minutes):
    with sessions.teacher_round_scope(code, round_id, token, historical=True) as (db, room, round_, _):
        pack = TopicPack.model_validate(room.pack_snapshot)
        if pack.provenance != "CURATED":
            return None
        evidence = read_investigation(db, round_, pack)
        plan = intervention_plan(pack, evidence, minutes)
        actions = {action.intervention_id: action for action in plan.steps if action.affected_count >= EVIDENCE_MINIMUM}
        if not actions:
            return None
        approved = [{
            "id": item.intervention_id, "explanation": item.explanation, "minutes": item.estimated_minutes,
            "affected_count": item.affected_count, "approved_steps": item.steps,
            "has_demonstration": bool(item.demonstration or item.simulation_id),
        } for item in actions.values()]
        context = json.dumps({"approved_topic": pack.title, "minutes": minutes, "approved_actions": approved},
                             ensure_ascii=False, sort_keys=True)
        revision = sha256(context.encode()).hexdigest()
        return SynthesisInput(revision, context, actions)


def result(data, choice):
    selected = choice.ordered_action_ids
    if len(selected) != len(set(selected)) or not set(selected) <= data.actions.keys():
        raise DomainError(502, "GEMINI_INVALID_OUTPUT", "Gemini selected actions outside the approved teaching plan.")
    actions = [data.actions[key] for key in selected]
    opening = {
        "EXPLANATION": "Start with the central explanation.",
        "DEMONSTRATION": "Open with a concrete example or demonstration.",
        "CHECK": "Start with a quick question to surface the reasoning.",
    }[choice.opening]
    if choice.opening == "DEMONSTRATION" and not (actions[0].demonstration or actions[0].simulation_id):
        opening = "Start with the first approved teaching step."
    return SynthesisResult(status="READY", revision=data.revision, opening=opening, actions=actions)
