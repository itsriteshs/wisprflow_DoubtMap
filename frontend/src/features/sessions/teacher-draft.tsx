"use client";

import { MicrophoneTest } from "@/features/voice/voice-input";

import { useEffect, useRef, useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";
import type { TeacherIntent } from "@/lib/api/intent";
import { updateDraft } from "./draft-intent";
import { TeacherCommand } from "./teacher-command";
import { api, ApiError, type Capabilities, type TopicSummary } from "@/lib/api/client";
import { previewDraft, type GeneratedDraft } from "@/lib/api/generated";
import { GeneratedDraftEditor } from "./generated-draft";
import { sessionsApi, type ApprovedGraph, type CreateSession, type Language, languages } from "@/lib/api/sessions";
import { clearPendingTeacher, makeToken, rememberPendingTeacher, readPendingTeacher, rememberToken, usePendingTeacher } from "./browser-session";
import { card, ConceptGraph, field, primary, secondary, SessionError, Workspace } from "./ui";

export function TeacherDraft() {
  const router = useRouter();
  const pending = usePendingTeacher();
  const [topics, setTopics] = useState<TopicSummary[]>([]);
  const [catalogLoaded, setCatalogLoaded] = useState(false);
  const [catalogError, setCatalogError] = useState<unknown>(null);
  const [catalogAttempt, setCatalogAttempt] = useState(0);
  const [voiceLanguage, setVoiceLanguage] = useState<Language>("en");
  const [topicId, setTopicId] = useState("");
  const [objectives, setObjectives] = useState<string[]>([]);
  const [duration, setDuration] = useState("120");
  const [expected, setExpected] = useState("");
  const [mode, setMode] = useState<NonNullable<CreateSession["mode"]>>("QUICK");
  const [reflection, setReflection] = useState(false);
  const [caps, setCaps] = useState<Capabilities>();
  const [notes, setNotes] = useState("");
  const lastTranscript = useRef("");
  const [suggestGeneration, setSuggestGeneration] = useState(false);
  const [invite, setInvite] = useState("");
  const [proposal, setProposal] = useState<GeneratedDraft | null>(null);
  const [generatedToken, setGeneratedToken] = useState("");
  const [interpreting, setInterpreting] = useState(false);
  const creating = useRef(false);
  const [graph, setGraph] = useState<ApprovedGraph | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [busy, setBusy] = useState<"preview" | "create" | "generation" | null>(null);

  useEffect(() => {
    const lifetime = new AbortController();
    const signal = AbortSignal.any([lifetime.signal, AbortSignal.timeout(10_000)]);
    void api.capabilities(signal).then((value) => {
      if (!lifetime.signal.aborted) setCaps(value);
    }).catch(() => {});
    api.topics(signal).then((available) => {
      if (!lifetime.signal.aborted) {
        setTopics(available);
        setCatalogLoaded(true);
      }
    }).catch((reason) => {
      if (!lifetime.signal.aborted) setCatalogError(reason);
    });
    return () => lifetime.abort();
  }, [catalogAttempt]);

  const availableTopics = proposal ? [...topics, { ...proposal.preview, concepts: proposal.lesson.concepts }] : topics;
  const topic = availableTopics.find((item) => item.id === topicId);

  const durationSeconds = Number(duration);
  const durationValid = Number.isInteger(durationSeconds) && durationSeconds >= 30 && durationSeconds <= 300;
  const expectedSize = Number(expected);
  const expectedValid = Number.isInteger(expectedSize) && expectedSize >= 1 && expectedSize <= 1000;
  const draft = { topic_id: topicId || null, concept_ids: objectives,
    duration_seconds: durationValid ? durationSeconds : null, expected_size: expectedValid ? expectedSize : null };
  const suggestedCapacity = caps?.reasoner === "AVAILABLE" && caps.stt === "AVAILABLE"
    ? Math.min(caps.limits.max_requests_per_day, Math.floor(caps.limits.max_requests_per_minute * durationSeconds / 60)) : null;

  function useProposal(value: GeneratedDraft | null) {
    setProposal(value);
    setTopicId(value?.topic_id ?? "");
    setObjectives(value?.lesson.objectives ?? []);
    setGraph(value?.preview ?? null);
    if (value?.lesson.duration_seconds != null) setDuration(String(value.lesson.duration_seconds));
    if (value?.lesson.expected_size != null) setExpected(String(value.lesson.expected_size));
  }

  async function assessmentPreview(topic: string, objectives: string[]) {
    if (proposal?.topic_id !== topic) return sessionsApi.preview(topic, objectives);
    const current = await previewDraft(topic, objectives, generatedToken);
    if (current.revision !== proposal.revision) throw new Error("This draft changed. Review its latest revision.");
    return current.preview;
  }

  async function applyCommand(intent: TeacherIntent | null) {
    if (intent?.action === "CLARIFY" && !topic && caps?.topic_generation && caps.topic_generation !== "UNAVAILABLE"
      && /\b(check|assess|taught|explained|lecture)\b/i.test(lastTranscript.current)) {
      setSuggestGeneration(true);
    }
    if (!intent || intent.action === "CLARIFY" || intent.action === "UNSUPPORTED") return;
    setError(null);
    if (intent.action === "CONFIRM_DRAFT") {
      if (!topic || !objectives.length || !durationValid) {
        throw new Error("Set a topic, objectives and a valid duration before confirming.");
      }
      setGraph(await assessmentPreview(topic.id, objectives));
      return;
    }
    if (intent.action !== "CREATE_DRAFT" && intent.action !== "MODIFY_DRAFT") return;
    const next = updateDraft(draft, intent);
    setGraph(null);
    setTopicId(next.topic_id ?? "");
    setObjectives(next.concept_ids);
    if (next.duration_seconds !== null) setDuration(String(next.duration_seconds));
    if (next.expected_size != null) setExpected(String(next.expected_size));
    if (next.topic_id && next.concept_ids.length) {
      setGraph(await assessmentPreview(next.topic_id, next.concept_ids));
    }
  }

  async function preview(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    if (!topic || !objectives.length) {
      setError(new Error("Choose a topic and at least one learning objective."));
      return;
    }
    setBusy("preview");
    try {
      setGraph(await assessmentPreview(topic.id, objectives));
    } catch (reason) {
      setError(reason);
    } finally {
      setBusy(null);
    }
  }

  async function confirm() {
    const previous = pending ?? readPendingTeacher();
    if (creating.current || interpreting || (!previous && !graph)) return;
    if (!previous && !durationValid) {
      setError(new Error("Enter an assessment duration from 30 to 300 seconds."));
      return;
    }
    if (!previous && expected && (!Number.isInteger(Number(expected)) || Number(expected) < 1 || Number(expected) > 1000)) {
      setError(new Error("Enter an expected classroom size from 1 to 1000."));
      return;
    }
    creating.current = true;
    setError(null);
    setBusy("create");
    try {
      let body: CreateSession;
      if (previous) {
        body = JSON.parse(previous) as CreateSession;
      } else {
        const generated = proposal?.topic_id === graph!.id ? proposal : null;
        body = {
          teacher_token: generated ? generatedToken : makeToken("teacher"),
          topic_id: graph!.id,
          objective_ids: graph!.objective_ids,
          duration_seconds: Number(duration),
          ...(expected ? { expected_size: Number(expected) } : {}),
          ...(generated ? { draft_revision: generated.revision } : {}),
          ...(mode === "QUICK" ? {} : { mode }),
          ...(reflection && mode !== "OPEN" ? { final_reflection: true } : {}),
        };
        rememberPendingTeacher(body);
      }
      const created = await sessionsApi.create(body);
      rememberToken("teacher", created.code, body.teacher_token);
      clearPendingTeacher();
      router.replace(`/teacher/${created.code}`);
    } catch (reason) {
      if (reason instanceof ApiError && [400, 404, 409, 410, 422].includes(reason.status)) clearPendingTeacher();
      setError(reason);
      setBusy(null);
      creating.current = false;
    }
  }

  return (
    <Workspace title="What did you teach today?" variant="teacher">
      <SessionError error={catalogError} retry={() => {
        setCatalogError(null);
        setCatalogAttempt((count) => count + 1);
      }} />
      {!catalogLoaded && !catalogError && <p role="status">Loading topics…</p>}
      <SessionError error={error} />
      {pending && (
        <section className={card}>
          <p className="mb-3">A lobby creation request is pending in this tab. Retry to recover the same lobby.</p>
          <button type="button" className={primary} disabled={!!busy || interpreting} onClick={confirm}>
            {busy ? "Creating lobby…" : "Retry lobby creation"}
          </button>
        </section>
      )}
      {catalogLoaded && !topics.length && <p>No topics are available.</p>}
      <div className="teacher-draft-grid">
      <section className={`${card} voice-draft space-y-4`} aria-labelledby="teacher-voice">
        <h2 id="teacher-voice" className="text-xl font-semibold">Draft instruction</h2>
        <p>Describe the concepts you want to check and how much time students should have.</p>
        <blockquote className="transcript-card">“Check slow start and congestion avoidance for two minutes.”</blockquote>
        <MicrophoneTest />
        <label className="block font-semibold">Instruction language
          <select className={field} value={voiceLanguage} onChange={(event) => setVoiceLanguage(event.target.value as Language)}>
            {Object.entries(languages).map(([key, name]) => <option key={key} value={key}>{name}</option>)}
          </select>
        </label>
        <TeacherCommand scope={{ purpose: "TEACHER_DRAFT", language: voiceLanguage }} draft={draft}
          disabled={!!busy || !!pending || !catalogLoaded} onBusy={setInterpreting}
          draftToken={proposal?.topic_id === topicId ? generatedToken : undefined}
          onTranscript={(text, access) => {
            lastTranscript.current = text;
            setSuggestGeneration(false);
            setNotes(text.slice(0, 1600));
            setInvite(access);
          }}
          onIntent={applyCommand} title="Confirmed draft instruction" />
      </section>
      <div className="min-w-0 space-y-4">
      {!pending && <GeneratedDraftEditor notes={notes} setNotes={setNotes} invite={invite} caps={caps} proposal={proposal}
        accessToken={() => {
          if (generatedToken) return generatedToken;
          const token = makeToken("teacher");
          setGeneratedToken(token);
          return token;
        }}
        onDraft={useProposal} disabled={!!busy || interpreting} suggested={suggestGeneration}
        onBusy={(active) => setBusy(active ? "generation" : null)} />}
      {topics.length > 0 && !pending && (
        <form onSubmit={preview} className={`${card} space-y-4`}>
          <h2 className="text-xl font-semibold">Assessment settings</h2>
          <fieldset disabled={!!busy || interpreting} className="space-y-4">
            <div className="space-y-1">
              <label htmlFor="topic" className="font-semibold">Topic</label>
              <select id="topic" className={field} value={topicId} required onChange={(event) => {
                setTopicId(event.target.value);
                setObjectives([]);
                setGraph(null);
              }}>
                <option value="">Select a topic</option>
              {availableTopics.map((item) => <option key={item.id} value={item.id}>{item.title}</option>)}
              </select>
            </div>
            <label className="block font-semibold">Assessment mode
              <select className={field} value={mode} onChange={(event) => {
                setMode(event.target.value as NonNullable<CreateSession["mode"]>);
                setGraph(null);
              }}>
                <option value="QUICK">Quick check</option>
                <option value="BALANCED">Balanced coverage</option>
                <option value="OPEN">Open reflection only</option>
              </select>
            </label>
            {mode !== "OPEN" && <label className="flex items-center gap-2 font-semibold">
              <input type="checkbox" checked={reflection} onChange={(event) => {
                setReflection(event.target.checked);
                setGraph(null);
              }} />
              Offer a final reflection if time allows
            </label>}
            {topic && (
              <fieldset className="space-y-2">
                <legend className="mb-1 font-semibold">Learning objectives</legend>
                {topic.concepts.map(({ id, label }) => (
                  <label className="choice-row flex items-center gap-2" key={id}>
                    <input type="checkbox" checked={objectives.includes(id)} onChange={(event) => {
                      const checked = event.target.checked;
                      setObjectives((previous) => checked ? [...previous, id] : previous.filter((item) => item !== id));
                      setGraph(null);
                    }} />
                    {label}
                  </label>
                ))}
              </fieldset>
            )}
            <div className="grid gap-4 sm:grid-cols-2">
              <div className="space-y-1">
                <label htmlFor="duration" className="font-semibold">Duration (seconds)</label>
                <input id="duration" className={field} type="number" min="30" max="300" step="1"
                  required value={duration} aria-describedby="duration-help"
                  onChange={(event) => { setDuration(event.target.value); setGraph(null); }} />
                <p id="duration-help" className="text-sm text-slate-600">Enter 30–300 seconds.</p>
              </div>
              <div className="space-y-1">
                <label htmlFor="expected" className="font-semibold">Expected classroom size (optional)</label>
                <input id="expected" className={field} type="number" min="1" max="1000" step="1"
                  value={expected} onChange={(event) => { setExpected(event.target.value); setGraph(null); }} />
              </div>
            </div>
            <button type="submit" className={secondary}>{busy === "preview" ? "Loading preview…" : "Preview assessment"}</button>
          </fieldset>
        </form>
      )}
      {graph && !pending && (
        <section aria-labelledby="assessment-preview" className={`${card} space-y-4`}>
          <h2 id="assessment-preview" className="text-xl font-semibold">Assessment preview</h2>
          <p>{graph.title} · {duration} seconds{expected && ` · ${expected} expected`}</p>
          <p>{mode === "OPEN" ? "One optional reflection per student. Curated criteria can recognize some evidence without scoring the reflection."
            : mode === "QUICK" ? "Up to two concepts per student." : `Up to ${Math.max(2, Math.min(4, Math.floor(durationSeconds / 50)))} concepts per student.`}
            {mode !== "OPEN" && " The questions adapt to available time and classroom evidence."}
            {mode !== "OPEN" && reflection && " The check will leave room for an optional final reflection when possible."}</p>
          {expectedValid && suggestedCapacity !== null && expectedSize * 2 > suggestedCapacity && (
            <p role="status">A recording and analysis for each student would need about {expectedSize * 2} provider requests.
              This time window supports roughly {suggestedCapacity} at the configured rate. Allow more time or use text with basic checking.</p>
          )}
          <ConceptGraph graph={graph} />
          {!!graph.questions?.length && (
            <div>
              <h3 className="font-semibold">Assessment questions</h3>
              <ul className="list-disc pl-6">{graph.questions.map((question, index) => <li key={index}>{question}</li>)}</ul>
            </div>
          )}
          {!!graph.question_bank?.length && <details>
            <summary className="cursor-pointer font-semibold">Question bank · {graph.question_bank.length}
              {" "}{proposal?.topic_id === graph.id ? "proposed" : "approved"} questions</summary>
            <ul className="space-y-2 pt-2">{graph.question_bank.map((question) => <li key={question.id}>
              <strong>{question.kind === "INITIAL" ? "Initial" : question.kind === "FOLLOWUP" ? "Probe" : "Reassessment"}</strong>
              {" · "}{question.text}
              <p className="text-sm">{question.languages.map((language) => languages[language as Language] ?? language).join(", ")}</p>
            </li>)}</ul>
          </details>}
          <button type="button" className={primary} disabled={!!busy || interpreting} onClick={confirm}>
            {busy === "create" ? "Creating lobby…" : "Confirm and create lobby"}
          </button>
        </section>
      )}
      </div>
      </div>
    </Workspace>
  );
}
