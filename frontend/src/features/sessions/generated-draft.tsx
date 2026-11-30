"use client";

import { useState } from "react";
import type { Capabilities } from "@/lib/api/client";
import { generateDraft, saveDraft, type GeneratedDraft } from "@/lib/api/generated";
import { card, field, primary, secondary, SessionError } from "./ui";

export function GeneratedDraftEditor({ notes, setNotes, caps, invite, accessToken, proposal, onDraft, disabled, onBusy, suggested }: {
  notes: string; setNotes: (value: string) => void; caps: Capabilities | undefined; invite: string;
  accessToken: () => string; proposal: GeneratedDraft | null;
  onDraft: (draft: GeneratedDraft | null) => void; disabled: boolean; onBusy: (busy: boolean) => void;
  suggested: boolean;
}) {
  const [error, setError] = useState<unknown>();
  const [consent, setConsent] = useState(false);
  const [code, setCode] = useState("");
  const [working, setWorking] = useState(false);
  const [edit, setEdit] = useState<string>();
  const provider = caps?.topic_generation;

  async function run(operation: () => Promise<GeneratedDraft>) {
    if (working || disabled) return;
    setWorking(true);
    setError(null);
    onBusy(true);
    try {
      onDraft(await operation());
      setEdit(undefined);
    } catch (reason) {
      setError(reason);
    } finally {
      setWorking(false);
      onBusy(false);
    }
  }

  return <details className={`${card} space-y-3`} open={proposal || suggested ? true : undefined}>
    <summary className="cursor-pointer font-semibold">Draft a custom topic</summary>
    {!provider || provider === "UNAVAILABLE" ? <p>Custom topic generation is unavailable. Choose a curated topic in Assessment settings.</p> :
      <>
        <label className="block font-semibold">Lesson description
          <textarea className={field} rows={4} maxLength={1600} value={notes}
            onChange={(event) => setNotes(event.target.value)} disabled={working || disabled} />
        </label>
        <p className="text-sm">Describe the subject and what students should explain. Keep names and private details out of the lesson description.</p>
        {caps?.voice_access === "INVITE_REQUIRED" && !invite && (
          <label className="block font-semibold">AI access code
            <input className={field} type="password" value={code} autoComplete="off" maxLength={256}
              onChange={(event) => setCode(event.target.value)} />
          </label>
        )}
        <label className="flex items-center gap-2 text-sm">
          <input type="checkbox" checked={consent} onChange={(event) => setConsent(event.target.checked)} />
          Share this lesson description with {provider === "GEMINI" ? "Gemini" : "Groq"} to propose assessment content.
        </label>
        <button className={primary} type="button" disabled={!consent || notes.trim().length < 3 || working || disabled}
          onClick={() => void run(() => generateDraft(notes, accessToken(),
            caps?.voice_access === "PUBLIC" ? "public" : invite || code.trim()))}>
          {working ? "Working…" : proposal ? "Generate a new proposal" : "Generate draft for review"}
        </button>
      </>}
    <SessionError error={error} />
    {proposal && <>
      <p role="status">AI proposal via {proposal.provider}. Review the content and graph before creating a lobby.</p>
      <ul className="space-y-2">{proposal.lesson.concepts.map((concept) => <li key={concept.id}>
        <details className="rounded-lg border p-3">
          <summary className="font-semibold">{concept.label}</summary>
          <p>Initial · {concept.initial}</p>
          <p>Probe · {concept.probe}</p>
          <p>Reassessment · {concept.reassessment}</p>
          <p>Expected reasoning · {concept.rubric}</p>
          <p>Misconception · {concept.misconception}</p>
          <p>Teaching response · {concept.correction} {concept.example}</p>
          {concept.prerequisite_evidence && <p>Prerequisite rationale · {concept.prerequisite_evidence}</p>}
        </details>
      </li>)}</ul>
      {edit === undefined ? <button className={secondary} type="button" disabled={disabled || working}
        onClick={() => { setEdit(JSON.stringify(proposal.lesson, null, 2)); }}>Edit proposed content</button> :
        <div className="space-y-2">
          <label className="block font-semibold">Draft content (JSON)
            <textarea rows={12} value={edit} className={`${field} font-mono text-sm`} disabled={working || disabled}
              onChange={(event) => setEdit(event.target.value)} />
          </label>
          <button className={primary} type="button" disabled={working || disabled} onClick={() => {
            void run(async () => {
              const lesson: unknown = JSON.parse(edit);
              return saveDraft(proposal, lesson, accessToken());
            });
          }}>Save and review edits</button>
          <button className={secondary} type="button" disabled={working} onClick={() => setEdit(undefined)}>Cancel edits</button>
        </div>}
      <button className={secondary} type="button" disabled={working || disabled} onClick={() => {
        setEdit(undefined);
        onDraft(null);
      }}>Use a curated topic instead</button>
    </>}
  </details>;
}
