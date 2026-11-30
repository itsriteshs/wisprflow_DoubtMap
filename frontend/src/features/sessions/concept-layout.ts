import type { ApprovedGraph } from "@/lib/api/sessions";

export function conceptLayout(graph: ApprovedGraph, vertical = false) {
  const levels = new Map(graph.concepts.map(({ id }) => [id, 0]));
  for (let index = 0; index < graph.concepts.length - 1; index += 1) {
    for (const { from, to } of graph.edges) {
      levels.set(to, Math.max(levels.get(to) ?? 0, (levels.get(from) ?? 0) + 1));
    }
  }
  const rows = new Map<number, number>();
  return graph.concepts.map(({ id, label }) => {
    const level = levels.get(id) ?? 0;
    const row = rows.get(level) ?? 0;
    rows.set(level, row + 1);
    const columns = Math.min(graph.concepts.length, 2);
    return { id, label, position: vertical
      ? { x: (row % columns) * 235, y: (level * Math.ceil(graph.concepts.length / columns) + Math.floor(row / columns)) * 152 }
      : { x: level * 270, y: row * 148 } };
  });
}

export function observedRate(rate: number | null) {
  return rate === null ? "No classified responses" : `${new Intl.NumberFormat("en", {
    style: "percent", maximumFractionDigits: 1,
  }).format(rate)} observed misconception rate`;
}
