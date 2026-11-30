import type { DraftContext, TeacherIntent } from "@/lib/api/intent";

export function updateDraft(current: DraftContext, intent: TeacherIntent): DraftContext {
  const topic = intent.topic_id ?? current.topic_id;
  return {
    topic_id: topic,
    concept_ids: intent.concept_ids.length ? intent.concept_ids : topic === current.topic_id ? current.concept_ids : [],
    duration_seconds: intent.duration_seconds ?? current.duration_seconds,
    ...(intent.expected_size != null || current.expected_size != null
      ? { expected_size: intent.expected_size ?? current.expected_size } : {}),
  };
}
