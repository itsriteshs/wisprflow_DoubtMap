from pathlib import Path
from typing import Iterable

from app.schemas.foundation import ConceptSummary, TopicSummary
from app.schemas.topics import ApprovedGraph, PreviewQuestion, PublicEdge, TopicPack


def load_topic_packs() -> dict[str, TopicPack]:
    root = Path(__file__).resolve().parents[3] / "content" / "topic-packs"
    packs = {}
    for path in sorted(root.glob("*.pack.json")):
        pack = TopicPack.model_validate_json(path.read_bytes())
        if pack.id in packs:
            raise ValueError("Duplicate topic pack ID.")
        packs[pack.id] = pack
    if not packs:
        raise ValueError("No topic packs found.")
    return packs


def summary(pack: TopicPack) -> TopicSummary:
    return TopicSummary(
        id=pack.id, version=pack.version, title=pack.title, description=pack.description,
        concepts=tuple(ConceptSummary(id=c.id, label=c.label) for c in pack.concepts),
    )


def approved_graph(pack: TopicPack, objective_ids: Iterable[str]) -> ApprovedGraph:
    objectives = set(objective_ids)
    catalog = {concept.id: concept for concept in pack.concepts}
    if not objectives <= catalog.keys():
        raise ValueError("Unknown learning objective.")
    focus = set(objectives)
    pending = list(objectives)
    while pending:
        for prerequisite in catalog[pending.pop()].prerequisite_ids:
            if prerequisite not in focus:
                focus.add(prerequisite)
                pending.append(prerequisite)
    public = summary(pack)
    # An empty selection is the safe catalog preview.
    visible = focus if objectives else catalog.keys()
    return ApprovedGraph(
        id=public.id, version=public.version, title=public.title, description=public.description,
        objective_ids=tuple(c.id for c in pack.concepts if c.id in objectives),
        concepts=tuple(c for c in public.concepts if c.id in visible),
        questions=tuple(
            question.text_by_language["en"] for question in pack.questions
            if question.kind == "INITIAL" and question.concept_id in objectives
        ),
        question_bank=tuple(PreviewQuestion(id=question.id, concept_id=question.concept_id, kind=question.kind,
                                           text=question.text_by_language["en"], languages=tuple(sorted(question.text_by_language)))
                            for question in pack.questions if question.concept_id in visible),
        edges=tuple(
            PublicEdge.model_validate({"from": edge.prerequisite, "to": edge.dependent})
            for edge in pack.edges if {edge.prerequisite, edge.dependent} <= visible
        ),
    )
