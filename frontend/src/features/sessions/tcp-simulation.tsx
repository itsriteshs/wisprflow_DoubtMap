"use client";

import { useState } from "react";
import { CartesianGrid, Legend, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import type { Dashboard } from "@/lib/api/dashboard";
import { thresholds, type SimulationConfig } from "@/lib/api/sessions";
import { card, field, secondary } from "./ui";
import { isMisconceptionModel, misconceptionModels, tcpCurves, type MisconceptionModel } from "./tcp-curves";

export function TcpSimulation({ config, dashboard, focus, disabled, onUpdate, onClose }: {
  config: SimulationConfig;
  dashboard: Dashboard;
  focus: string;
  disabled: boolean;
  onUpdate: (patch: Partial<SimulationConfig>) => void;
  onClose: () => void;
}) {
  const [selection, setSelection] = useState<MisconceptionModel>();
  const related = dashboard.clusters.filter((cluster) => cluster.count > 0 && isMisconceptionModel(cluster.misconception_id));
  related.sort((a, b) => Number(b.concept_id === focus) - Number(a.concept_id === focus)
    || b.count - a.count || a.misconception_id.localeCompare(b.misconception_id));
  const supported = [...new Set(related.map((cluster) => cluster.misconception_id).filter(isMisconceptionModel))];
  const choices = supported.length ? supported : (Object.keys(misconceptionModels) as MisconceptionModel[]);
  const model = selection && choices.includes(selection) ? selection : choices[0];
  const cluster = related.find((item) => item.misconception_id === model);
  const concept = dashboard.concepts.find((item) => item.concept_id === cluster?.concept_id);
  const points = tcpCurves(config.threshold, model);
  const atThreshold = points.find(({ correct }) => correct === config.threshold)!;
  const following = points[atThreshold.rtt + 1];
  return (
    <section className={`${card} space-y-4`} aria-label="TCP congestion window simulation">
      <div className="flex flex-wrap justify-between gap-2">
        <h2 className="text-xl font-semibold">TCP congestion window simulation</h2>
        <button type="button" className={secondary} onClick={onClose}>Back to concept map</button>
      </div>
      <p>{cluster ? `${concept?.label ?? cluster.concept_id} · ${cluster.count} supporting participant${cluster.count === 1 ? "" : "s"} · ${cluster.evidence_strength === "LIMITED" ? "Limited evidence" : "Supported finding"}`
        : `${model === "SS_LOSS_ONLY" ? "Slow start" : "Slow-start threshold"} · Illustrative misconception`}</p>
      {cluster && <p>{cluster.description}</p>}
      <div className="flex flex-wrap gap-4">
        <label>Threshold (segments)
          <select className={field} disabled={disabled} value={config.threshold}
            onChange={(event) => {
              const threshold = thresholds.find((value) => value === Number(event.target.value));
              if (threshold) onUpdate({ threshold });
            }}>
            {thresholds.map((threshold) => <option key={threshold}>{threshold}</option>)}
          </select>
        </label>
        <label>Comparison model
          <select className={field} value={model}
            onChange={(event) => { if (isMisconceptionModel(event.target.value)) setSelection(event.target.value); }}>
            {choices.map((choice) => <option key={choice} value={choice}>{misconceptionModels[choice].label}</option>)}
          </select>
        </label>
        <label className="flex items-center gap-2">
          <input type="checkbox" disabled={disabled} checked={config.show_misconception}
            onChange={(event) => onUpdate({ show_misconception: event.target.checked })} />
          Show incorrect curve
        </label>
      </div>
      <p>This simplified TCP teaching model assumes no packet loss. At RTT {atThreshold.rtt} the correct window reaches {config.threshold} segments.
        One RTT later it reaches {following.correct} segments{config.show_misconception ? ` and the incorrect model predicts ${following.incorrect}` : ""}.</p>
      <div className="h-72" aria-label="Congestion window in segments by round-trip time">
        <ResponsiveContainer width="100%" height="100%" minWidth={0}>
          <LineChart data={points} margin={{ top: 10, right: 20, bottom: 16, left: 14 }}>
            <CartesianGrid strokeDasharray="3 3" />
            <XAxis dataKey="rtt" label={{ value: "RTT", position: "insideBottom", offset: -10 }} />
            <YAxis allowDecimals={false} label={{ value: "Window (segments)", angle: -90, position: "insideLeft" }} />
            <Tooltip />
            <Legend verticalAlign="top" />
            <ReferenceLine y={config.threshold} stroke="#64748b" strokeDasharray="5 5" />
            <Line dataKey="correct" name="Correct behavior" stroke="#047857" strokeWidth={3} isAnimationActive={false} />
            {config.show_misconception && <Line dataKey="incorrect" name="Incorrect behavior" stroke="#b45309"
              strokeDasharray="6 4" strokeWidth={2} isAnimationActive={false} />}
          </LineChart>
        </ResponsiveContainer>
      </div>
      <p>{misconceptionModels[model].explanation}</p>
      <p>Ask students to predict the next window. Compare both curves, try a different threshold, then check understanding again.</p>
    </section>
  );
}
