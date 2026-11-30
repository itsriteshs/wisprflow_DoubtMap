"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { Background, Controls, MarkerType, Position, ReactFlow, type Node, type ReactFlowInstance } from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import type { ConceptStats, Dashboard } from "@/lib/api/dashboard";
import type { ApprovedGraph } from "@/lib/api/sessions";
import { conceptLayout, observedRate } from "./concept-layout";
import { card, secondary } from "./ui";

function evidenceColor(counts?: ConceptStats) {
  if (counts?.assessed_unique) {
    if (counts.understood === counts.assessed_unique) return "var(--success-bg)";
    if (counts.misconception === counts.assessed_unique) return "var(--error-bg)";
    return "var(--warning-bg)";
  }
  return "var(--unknown-bg)";
}

function conceptBar(concept: ConceptStats) {
  return [
    { label: "understood", count: concept.understood, color: "var(--success-bg)" },
    { label: "partial", count: concept.partial ?? 0, color: "var(--warning-bg)" },
    { label: "misconceptions", count: concept.misconception, color: "var(--error-bg)" },
    { label: "insufficient", count: concept.insufficient, color: "var(--unknown-bg)" },
    { label: "without a finding", count: Math.max(0, (concept.eligible ?? concept.assigned_unique) - concept.assessed_unique - concept.insufficient),
      color: "var(--border)" },
  ];
}

export function ClassroomDashboard({ graph, data, focus, onFocus }: {
  graph: ApprovedGraph; data: Dashboard; focus: string; onFocus: (id: string) => void;
}) {
  const graphArea = useRef<HTMLDivElement>(null);
  const [flow, setFlow] = useState<ReactFlowInstance | null>(null);
  const [vertical, setVertical] = useState(false);
  const structure = graph.concepts.map((concept) => concept.id + concept.label).join("|")
    + graph.edges.map((edge) => edge.from + ">" + edge.to).join("|");
  useEffect(() => {
    if (!graphArea.current) return;
    const observer = new ResizeObserver(([entry]) => setVertical(entry.contentRect.width < 540));
    observer.observe(graphArea.current);
    return () => observer.disconnect();
  }, []);
  useEffect(() => {
    if (!flow || !graphArea.current) return;
    let frame = 0;
    const observer = new ResizeObserver(() => {
      cancelAnimationFrame(frame);
      frame = requestAnimationFrame(() => { void flow.fitView({ padding: 0.2, maxZoom: 1.05 }); });
    });
    observer.observe(graphArea.current);
    return () => { cancelAnimationFrame(frame); observer.disconnect(); };
  }, [flow, structure, vertical]);
  const layout = useMemo(() => conceptLayout(graph, vertical), [graph, vertical]);
  const edges = useMemo(() => graph.edges.map(({ from, to }) => ({
    id: `${from}-${to}`, source: from, target: to, markerEnd: { type: MarkerType.ArrowClosed },
  })), [graph]);
  const stats = new Map(data.concepts.map((item) => [item.concept_id, item]));
  const suggested = data.recommendations[0]?.concept_ids[0];
  const detail = stats.get(focus) ?? (suggested ? stats.get(suggested) : undefined) ?? data.concepts[0];
  const clusters = data.clusters.filter((item) => item.concept_id === detail?.concept_id);
  const labels = new Map(graph.concepts.map(({ id, label }) => [id, label]));
  const nodes: Node[] = layout.map(({ id, label, position }) => {
    const counts = stats.get(id);
    return {
      id, position, selected: detail?.concept_id === id,
      sourcePosition: vertical ? Position.Bottom : Position.Right, targetPosition: vertical ? Position.Top : Position.Left,
      style: { width: 195, minHeight: 100, overflowWrap: "anywhere", padding: 8, borderRadius: 15, background: evidenceColor(counts),
        border: `2px solid ${detail?.concept_id === id ? "var(--blue)" : "var(--border-strong)"}`, color: "var(--foreground)" },
      ariaLabel: `${label}, ${counts?.status ?? "Not tested"}`,
      data: { label: <div><strong>{label}</strong><br />{counts?.status ?? "Not tested"}<br />
        {counts?.assessed_unique ?? 0} assessed · {counts?.understood ?? 0} understood · {counts?.misconception ?? 0} misconceptions
        {!!counts?.assessed_unique && counts.assessed_unique < 3 && <><br />Small sample</>}
        {!!counts?.prerequisite_support && <><br />Possible prerequisite gap</>}</div> },
    };
  });
  const { state } = data;

  return (
    <section className={`${card} min-w-0 space-y-4`} aria-labelledby="classroom-intelligence">
      <h2 id="classroom-intelligence" className="text-xl font-semibold">Classroom intelligence</h2>
      <div className="metric-grid text-sm" aria-label="Classroom metrics">
        <p>Submitted responses <strong>{state.submitted_count}</strong></p>
        <p>Completed assessment <strong>{state.completed_count}</strong></p>
        <p>Participants with classified evidence <strong>{state.classified_participant_count}</strong></p>
        <p>Pending assignments <strong>{state.pending_count}</strong></p>
        <p>Concepts with classified evidence <strong>{state.concepts_with_evidence} / {state.focus_concept_ids.length}</strong></p>
        <p>Misconception clusters <strong>{state.cluster_count}</strong></p>
      </div>
      {state.finalizing && <p role="status">Finalizing classroom intelligence. {state.processing_count} responses still being checked.</p>}
      {!!state.failed_count && <p role="status">{state.failed_count} responses could not be checked.</p>}
      {!!state.reflection_count && <p>{state.reflection_count} reflections submitted · {state.reflections_with_evidence} with evidence.</p>}
      {!!data.narrative?.length && <section aria-label="Classroom summary" className="space-y-2 rounded-xl bg-slate-50 p-4">
        <h3 className="font-semibold">Classroom summary</h3>
        {data.synthesis_note && <p className="font-medium">{data.synthesis_note}</p>}
        <ul className="space-y-1">{data.narrative.map((line) => <li key={line}>{line}</li>)}</ul>
      </section>}
      <section className="space-y-3" aria-label="Understanding by concept">
        <h3 className="font-semibold">Understanding by concept</h3>
        {data.concepts.map((concept) => {
          const segments = conceptBar(concept);
          const label = segments.map((item) => `${item.count} ${item.label}`).join(", ");
          return <div key={concept.concept_id} className="space-y-1">
            <p className="font-semibold">{concept.label}</p>
            <div role="img" aria-label={`${concept.label}: ${label}`} className="flex h-3 overflow-hidden rounded-full bg-slate-100">
              {segments.filter((item) => item.count > 0).map((item) => <span key={item.label}
                style={{ flex: item.count, background: item.color }} />)}
            </div>
            <p className="text-sm">{concept.assessed_unique} assessed of {concept.eligible ?? state.joined_count} eligible · {label}
              {!!concept.failed && ` · ${concept.failed} checking failures`}</p>
          </div>;
        })}
      </section>
      <details className="text-sm">
        <summary>Processing details</summary>
        <p>{state.submitted_attempt_count} confirmed turns · {state.processing_count} being checked · {state.failed_count} failed</p>
        <p>Provider mode {state.provider_mode}</p>
      </details>
      {data.clusters[0] ? <p><strong>First concept to revisit</strong> {data.clusters[0].description}
        {" "}{data.clusters[0].count} of {data.clusters[0].classified_denominator} classified for this concept.</p>
        : <p>{state.classified_participant_count ? "No misconceptions demonstrated in the classified responses so far."
          : "Collect classified responses to see what the class understood and where to revisit."}</p>}
      <p className="text-sm text-slate-600">Updated {new Date(state.server_now).toLocaleTimeString()}</p>
      <p className="text-sm text-slate-600">Rates describe the participants assessed for each concept. Adaptive sampling limits classroom-wide conclusions. Edges show approved prerequisites.</p>
      <div className="graph-legend" aria-label="Concept status legend">
        <span style={{ background: "var(--success-bg)" }}>Demonstrated understanding</span>
        <span style={{ background: "var(--error-bg)" }}>Misconception</span>
        <span style={{ background: "var(--warning-bg)" }}>Mixed or limited</span>
        <span style={{ background: "var(--unknown-bg)" }}>Untested or insufficient</span>
      </div>
      <div className="dashboard-detail-grid">
      <div className="min-w-0 space-y-3">
      <div ref={graphArea} className="h-[380px] w-full rounded-lg border border-slate-200" aria-label="Interactive concept graph">
        <ReactFlow nodes={nodes} edges={edges} onNodeClick={(_, node) => onFocus(node.id)}
          nodesDraggable={false} nodesConnectable={false} onInit={setFlow} fitView fitViewOptions={{ padding: 0.2, maxZoom: 1.05 }}
          minZoom={0.2} maxZoom={2} proOptions={{ hideAttribution: false }}>
          <Background />
          <Controls showInteractive={false} aria-label="Graph zoom and fit controls" />
        </ReactFlow>
      </div>
      <div className="flex flex-wrap gap-2" aria-label="Select a concept">
        {layout.map(({ id, label }) => <button key={id} type="button" className={secondary}
          aria-pressed={detail?.concept_id === id} onClick={() => onFocus(id)}>{label}</button>)}
      </div>
      </div>
      {detail && (
        <section className="space-y-2 rounded-lg border border-slate-200 p-4" aria-label="Concept detail">
          <h3 className="font-semibold">{detail.label}</h3>
          <p>{detail.explanation}</p>
          <p>{detail.status} · {observedRate(detail.misconception_rate)}</p>
          {detail.assessed_unique > 0 && <p>{detail.misconception} of {detail.assessed_unique} classified responses demonstrated a misconception.</p>}
          <p>{detail.understood} demonstrated understanding · {detail.partial ?? 0} partial · {detail.insufficient} insufficient · {detail.pending} pending · {detail.untested} not assigned</p>
          <p>{detail.processing} being checked · {detail.failed} checking failed · {detail.skipped} skipped · {detail.expired} timed out</p>
          {!!detail.prerequisite_support && <p>Possible prerequisite gap suggested by {detail.prerequisite_support} independent downstream diagnoses. Confirm with responses to this concept.</p>}
          <p>Prerequisites {graph.edges.filter(({ to }) => to === detail.concept_id).map(({ from }) => labels.get(from)).join(", ") || "None"}</p>
          <p>Downstream concepts {graph.edges.filter(({ from }) => from === detail.concept_id).map(({ to }) => labels.get(to)).join(", ") || "None"}</p>
          <h4 className="font-semibold">Misconception clusters</h4>
          {clusters.length ? <ul className="space-y-2">{clusters.map((item) => (
            <li key={item.misconception_id}>
              <p>{item.description} · {item.count} / {item.classified_denominator} classified · {item.evidence_strength === "LIMITED" ? "Limited evidence" : "Supported by multiple participants"}</p>
              {item.paraphrase && <p><strong>Illustrative answer</strong> {item.paraphrase}</p>}
            </li>
          ))}</ul> : <p>No supported misconceptions for this concept yet.</p>}
          {data.recommendations.find((item) => item.concept_ids.includes(detail.concept_id))?.explanation &&
            <p>Suggested review · {data.recommendations.find((item) => item.concept_ids.includes(detail.concept_id))?.explanation}</p>}
        </section>
      )}
      </div>
      {!!data.review_plan?.length && <section className="space-y-2" aria-label="Recommended reteaching">
        <h3 className="font-semibold">Suggested five-minute review</h3>
        <ol className="list-decimal space-y-2 pl-6">{data.review_plan.map((item) => <li key={item.intervention_id}>
          <p>{item.estimated_minutes} min · {item.explanation}</p>
          {item.steps.map((step) => <p key={step}>{step}</p>)}
        </li>)}</ol>
      </section>}
      <details className="space-y-2">
        <summary className="font-semibold">Participant evidence matrix</summary>
        {data.evidence_matrix?.length ? <div className="overflow-x-auto"><table className="w-full text-left text-sm">
          <thead><tr><th scope="col">Participant</th>{data.concepts.map((concept) => <th key={concept.concept_id} scope="col" className="p-2">{concept.label}</th>)}</tr></thead>
          <tbody>{data.evidence_matrix.map((row) => <tr key={row.label} className="border-t">
            <th scope="row" className="p-2">{row.label}</th>
            {data.concepts.map(({ concept_id }) => <td key={concept_id} className="p-2">
              {(row[`concept:${concept_id}`] ?? "Not assessed").toLowerCase().replaceAll("_", " ")}
            </td>)}
          </tr>)}</tbody>
        </table></div> : <p>Individual rows are hidden in small groups.</p>}
      </details>
      <details className="space-y-2">
        <summary className="font-semibold">Investigation decisions</summary>
        {data.allocation_summary.length ? <ul className="space-y-2">{data.allocation_summary.map((item) => (
          <li key={`${item.concept_id}:${item.reason_code}`}>
            <strong>{labels.get(item.concept_id)}</strong> · {item.reason_code} · {item.count} assignments
            <p>{item.reason} {item.pending} pending and {item.classified} classified for this concept.</p>
          </li>
        ))}</ul> : <p>Decisions appear when students receive questions.</p>}
      </details>
    </section>
  );
}
