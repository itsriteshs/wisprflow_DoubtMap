"use client";

import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import type { Comparison } from "@/lib/api/dashboard";
import type { ApprovedGraph } from "@/lib/api/sessions";
import { card } from "./ui";

export function ReassessmentReport({ result, graph }: { result: Comparison; graph: ApprovedGraph }) {
  const { participation, comparison } = result;
  const label = (key: string) => graph.concepts.find((concept) => concept.id === key)?.label ?? key;
  const measured = comparison.filter((item) => item.matched_classified > 0);
  const rate = (count: number, total: number) => `${Math.round(100 * count / total)}%`;
  return (
    <section className={`${card} min-w-0 space-y-4`} aria-label="Matched reassessment comparison">
      <h2 className="text-xl font-semibold">Matched reassessment comparison</h2>
      <p>{graph.title} · {result.finalized ? "Final results" : "Provisional results"}</p>
      <p>{participation.initial_joined} joined the initial assessment. {participation.reassessment_joined} joined the follow-up
        ({participation.returning_joined} returning, {participation.new_joined} new).</p>
      {!!measured.length && (
        <div className="h-64" aria-label="Matched participants demonstrating understanding">
          <ResponsiveContainer width="100%" height="100%" minWidth={0}>
            <BarChart data={measured.map((item) => ({ ...item, label: label(item.concept_id) }))}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis dataKey="label" />
              <YAxis allowDecimals={false} />
              <Tooltip />
              <Legend />
              <Bar dataKey="before_understood" name="Before understood" fill="#2a68db" isAnimationActive={false} />
              <Bar dataKey="after_understood" name="After understood" fill="#05465d" isAnimationActive={false} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}
      {comparison.map((item) => {
        const n = item.matched_classified;
        const delta = item.delta_percentage_points;
        return (
          <section key={item.concept_id} className="space-y-2 rounded border border-slate-200 p-3">
            <h3 className="font-semibold">{label(item.concept_id)}</h3>
            <p>{n} matched classified {n === 1 ? "participant" : "participants"}{n > 0 && n < 3 ? " · Limited matched sample" : ""}</p>
            {n ? <>
              <p>Before understood {item.before_understood}/{n} ({rate(item.before_understood, n)}).
                After understood {item.after_understood}/{n} ({rate(item.after_understood, n)}).</p>
              <p>{delta !== null && `${delta > 0 ? "+" : ""}${Number(delta.toFixed(1))} percentage points`}.
                {delta === 0 ? " Understanding was unchanged in the matched group."
                  : delta !== null && delta < 0 ? " Fewer matched participants demonstrated understanding in the follow-up."
                    : " More matched participants demonstrated understanding in the follow-up."}</p>
              <p>{item.transitions.m_u} misconception to understood · {item.transitions.m_m} persistent misconception ·
                {" "}{item.transitions.u_m} understood to misconception · {item.transitions.u_u} remained understood</p>
            </> : <p>There is insufficient matched classified evidence to calculate change.</p>}
            <p>{item.before_only_classified} classified only before · {item.after_only_classified} classified only after ·
              {" "}{item.insufficient_excluded} excluded with insufficient evidence and no classified outcome</p>
          </section>
        );
      })}
      <p>Results describe immediate responses from participants classified on the same concept in both rounds.</p>
    </section>
  );
}
