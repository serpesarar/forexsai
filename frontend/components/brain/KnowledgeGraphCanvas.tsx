"use client";

import React, { useMemo, useState } from "react";
import { AlertTriangle, CheckCircle2, Layers, ShieldAlert, XCircle } from "lucide-react";
import type { BrainEdgeItem, BrainNodeItem } from "@/lib/api/secondBrain";
import { useI18n } from "@/lib/i18n";

interface KnowledgeGraphCanvasProps {
  nodes: BrainNodeItem[];
  edges: BrainEdgeItem[];
  selectedSymbol: string;
  onSymbolChange: (symbol: string) => void;
  includeGraveyard: boolean;
  onIncludeGraveyardChange: (val: boolean) => void;
}

interface PositionedNode extends BrainNodeItem {
  x: number;
  y: number;
  r: number;
  color: string;
}

const SYMBOLS = ["ALL", "NDX.INDX", "GDAXI.INDX", "XAUUSD", "USOIL.FOREX"];

function nodeAccent(node: BrainNodeItem): string {
  if (node.evidence_class === "X" || node.evidence_class === "X*" || node.status === "GRAVEYARD") {
    return "#EA3943"; // Muted red
  }
  if (node.node_type === "danger_zone" || node.status === "ALERT") {
    return "#F5A623"; // Amber warning
  }
  if (node.node_type === "symbol") {
    return "#4F8CFF"; // Institutional AI blue
  }
  if (node.status === "LIVE" || node.evidence_class === "A" || node.evidence_class === "B+") {
    return "#16C784"; // Soft emerald
  }
  if (node.node_type === "news_event") {
    return "#38BDF8"; // Sky slate
  }
  return "#9AA4B2";
}

export default function KnowledgeGraphCanvas({
  nodes,
  edges,
  selectedSymbol,
  onSymbolChange,
  includeGraveyard,
  onIncludeGraveyardChange,
}: KnowledgeGraphCanvasProps) {
  const { t } = useI18n();
  const [selectedNodeId, setSelectedNodeId] = useState<string | null>(null);

  const { positioned, posMap, visibleEdges } = useMemo(() => {
    const W = 820;
    const H = 500;
    const cx = W / 2;
    const cy = H / 2;

    // Limit clutter for clear 2-second scan: prioritize symbols, regimes, dangers, news, top strategies
    const symNodes = nodes.filter((n) => n.node_type === "symbol");
    const regNodes = nodes.filter((n) => n.node_type === "regime");
    const dangerNodes = nodes.filter((n) => n.node_type === "danger_zone");
    const newsNodes = nodes.filter((n) => n.node_type === "news_event").slice(0, 14);
    const stratNodes = nodes
      .filter((n) => n.node_type === "strategy")
      .slice(0, 38);
    const lessonNodes = nodes.filter((n) => n.node_type === "lesson").slice(0, 14);

    const placeRing = (
      arr: BrainNodeItem[],
      rx: number,
      ry: number,
      radius: number,
      phaseOffset: number
    ): PositionedNode[] => {
      const count = Math.max(1, arr.length);
      return arr.map((n, idx) => {
        const angle = phaseOffset + (2 * Math.PI * idx) / count;
        return {
          ...n,
          x: cx + rx * Math.cos(angle),
          y: cy + ry * Math.sin(angle),
          r: radius,
          color: nodeAccent(n),
        };
      });
    };

    const allPos: PositionedNode[] = [
      ...placeRing(symNodes, 85, 62, 16, -Math.PI / 4),
      ...placeRing(regNodes, 165, 118, 11, 0.2),
      ...placeRing([...dangerNodes, ...newsNodes], 255, 175, 9, -0.5),
      ...placeRing([...stratNodes, ...lessonNodes], 355, 222, 6.5, 0.1),
    ];

    const map = new Map<string, PositionedNode>();
    for (const p of allPos) map.set(p.id, p);

    const vEdges = edges.filter((e) => map.has(e.source_id) && map.has(e.target_id)).slice(0, 180);
    return { positioned: allPos, posMap: map, visibleEdges: vEdges };
  }, [nodes, edges]);

  const selectedNode = useMemo(
    () => (selectedNodeId ? posMap.get(selectedNodeId) ?? null : positioned[0] ?? null),
    [selectedNodeId, posMap, positioned]
  );

  const connectedEdges = useMemo(() => {
    if (!selectedNode) return [];
    return visibleEdges.filter(
      (e) => e.source_id === selectedNode.id || e.target_id === selectedNode.id
    );
  }, [selectedNode, visibleEdges]);

  return (
    <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
      {/* Graph Viewport */}
      <div className="rounded-xl border border-white/[0.06] bg-[#141C2B] p-5 lg:col-span-2">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
          <div>
            <h3 className="text-base font-semibold text-[#E6EDF3]">{t("SecondBrain.graphTitle")}</h3>
            <p className="text-xs text-[#9AA4B2]">{t("SecondBrain.graphSubtitle")}</p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <select
              value={selectedSymbol}
              onChange={(e) => onSymbolChange(e.target.value)}
              className="rounded-lg border border-white/[0.08] bg-[#0B0F17] px-3 py-1.5 text-xs font-medium text-[#E6EDF3] outline-none focus:border-[#4F8CFF]/50"
            >
              {SYMBOLS.map((s) => (
                <option key={s} value={s}>
                  {s === "ALL" ? `${t("SecondBrain.graphFilterSymbol")}: ALL` : s}
                </option>
              ))}
            </select>
            <label className="inline-flex cursor-pointer items-center gap-2 rounded-lg border border-white/[0.08] bg-[#0B0F17] px-3 py-1.5 text-xs text-[#9AA4B2]">
              <input
                type="checkbox"
                checked={includeGraveyard}
                onChange={(e) => onIncludeGraveyardChange(e.target.checked)}
                className="accent-[#4F8CFF]"
              />
              <span>{t("SecondBrain.graphShowGraveyard")}</span>
            </label>
          </div>
        </div>

        {/* Institutional Dark SVG Knowledge Graph */}
        <div className="relative overflow-hidden rounded-lg border border-white/[0.05] bg-[#0B0F17]">
          <svg viewBox="0 0 820 500" className="h-[460px] w-full select-none">
            {/* Subtle concentric architectural rings */}
            {[85, 165, 255, 355].map((rx, idx) => (
              <ellipse
                key={rx}
                cx={410}
                cy={250}
                rx={rx}
                ry={[62, 118, 175, 222][idx]}
                fill="none"
                stroke="rgba(255,255,255,0.04)"
                strokeDasharray="3 5"
              />
            ))}

            {/* Edges */}
            {visibleEdges.map((edge) => {
              const s = posMap.get(edge.source_id);
              const tgt = posMap.get(edge.target_id);
              if (!s || !tgt) return null;
              const isHighlighted =
                selectedNode && (edge.source_id === selectedNode.id || edge.target_id === selectedNode.id);
              const stroke =
                edge.relation === "FAILS_IN"
                  ? "rgba(234,57,67,0.45)"
                  : edge.relation === "GUARDS"
                  ? "rgba(245,166,35,0.45)"
                  : edge.weight > 0.25
                  ? "rgba(22,199,132,0.40)"
                  : "rgba(79,140,255,0.22)";
              return (
                <line
                  key={edge.id}
                  x1={s.x}
                  y1={s.y}
                  x2={tgt.x}
                  y2={tgt.y}
                  stroke={isHighlighted ? "#4F8CFF" : stroke}
                  strokeWidth={isHighlighted ? 1.8 : 0.8}
                  opacity={selectedNode ? (isHighlighted ? 0.95 : 0.16) : 0.45}
                />
              );
            })}

            {/* Nodes */}
            {positioned.map((node) => {
              const isSelected = selectedNode?.id === node.id;
              return (
                <g
                  key={node.id}
                  className="cursor-pointer transition-opacity duration-150"
                  onClick={() => setSelectedNodeId(node.id)}
                >
                  {isSelected && (
                    <circle
                      cx={node.x}
                      cy={node.y}
                      r={node.r + 6}
                      fill="none"
                      stroke="#4F8CFF"
                      strokeWidth={1.6}
                      opacity={0.85}
                    />
                  )}
                  <circle
                    cx={node.x}
                    cy={node.y}
                    r={node.r}
                    fill={node.color}
                    fillOpacity={isSelected ? 1 : 0.85}
                    stroke="#0B0F17"
                    strokeWidth={1.5}
                  />
                  {(node.node_type === "symbol" || node.node_type === "regime" || isSelected) && (
                    <text
                      x={node.x}
                      y={node.y + node.r + 12}
                      textAnchor="middle"
                      fill="#E6EDF3"
                      fontSize={node.node_type === "symbol" ? 11 : 9.5}
                      fontWeight={node.node_type === "symbol" ? 600 : 500}
                    >
                      {node.label.length > 22 ? `${node.label.slice(0, 20)}…` : node.label}
                    </text>
                  )}
                </g>
              );
            })}
          </svg>

          {/* Compact Legend */}
          <div className="flex flex-wrap items-center gap-4 border-t border-white/[0.06] bg-[#111827]/90 px-4 py-2 text-[11px] text-[#9AA4B2]">
            <span className="inline-flex items-center gap-1.5">
              <span className="h-2.5 w-2.5 rounded-full bg-[#4F8CFF]" /> Symbol
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span className="h-2.5 w-2.5 rounded-full bg-[#16C784]" /> LIVE / Class A–B+
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span className="h-2.5 w-2.5 rounded-full bg-[#38BDF8]" /> News T50/T80
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span className="h-2.5 w-2.5 rounded-full bg-[#F5A623]" /> Danger Guard
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span className="h-2.5 w-2.5 rounded-full bg-[#EA3943]" /> Class-X Graveyard
            </span>
          </div>
        </div>
      </div>

      {/* Node Inspector Panel */}
      <div className="rounded-xl border border-white/[0.06] bg-[#141C2B] p-5">
        {!selectedNode ? (
          <p className="text-sm text-[#9AA4B2]">{t("SecondBrain.graphInspectorEmpty")}</p>
        ) : (
          <div className="space-y-4">
            <div className="flex items-start justify-between gap-2">
              <div>
                <span className="text-[11px] font-medium uppercase tracking-[0.08em] text-[#9AA4B2]">
                  {selectedNode.node_type} · {selectedNode.symbol || "GLOBAL"}
                </span>
                <h4 className="mt-1 text-base font-semibold text-[#E6EDF3]">{selectedNode.label}</h4>
              </div>
              <span
                className="inline-flex items-center gap-1 rounded-md px-2 py-0.5 text-xs font-semibold"
                style={{
                  backgroundColor: `${selectedNode.color}20`,
                  color: selectedNode.color,
                  border: `1px solid ${selectedNode.color}40`,
                }}
              >
                {selectedNode.evidence_class === "X" ? (
                  <XCircle className="h-3.5 w-3.5" />
                ) : selectedNode.status === "ALERT" ? (
                  <AlertTriangle className="h-3.5 w-3.5" />
                ) : (
                  <CheckCircle2 className="h-3.5 w-3.5" />
                )}
                {selectedNode.evidence_class} · {selectedNode.status}
              </span>
            </div>

            <p className="text-sm leading-relaxed text-[#9AA4B2]">{selectedNode.summary}</p>

            {(selectedNode.valid_from || selectedNode.valid_until) && (
              <div className="rounded-lg border border-white/[0.06] bg-[#0B0F17] p-3 text-xs">
                <div className="text-[11px] uppercase tracking-[0.08em] text-[#6B7280]">
                  {t("SecondBrain.graphValidWindow")}
                </div>
                <div className="mt-1 font-mono text-[#E6EDF3]">
                  {selectedNode.valid_from || "—"} → {selectedNode.valid_until || "ACTIVE"}
                </div>
              </div>
            )}

            {/* Key Metrics */}
            {selectedNode.metrics && Object.keys(selectedNode.metrics).length > 0 && (
              <div className="grid grid-cols-2 gap-2">
                {["wr", "avg_r", "sharpe", "n", "p_ev", "t50_median_min", "t80_median_min"].map((k) => {
                  const v = selectedNode.metrics[k];
                  if (v === undefined || v === null) return null;
                  const formatted =
                    k === "wr" || k === "p_ev"
                      ? `${(Number(v) * 100).toFixed(1)}%`
                      : k === "avg_r"
                      ? `${Number(v) >= 0 ? "+" : ""}${Number(v).toFixed(3)}R`
                      : String(v);
                  return (
                    <div key={k} className="rounded-lg border border-white/[0.06] bg-[#0B0F17] px-3 py-2">
                      <div className="text-[10px] uppercase tracking-[0.08em] text-[#6B7280]">{k}</div>
                      <div className="mt-0.5 text-sm font-semibold text-[#E6EDF3]">{formatted}</div>
                    </div>
                  );
                })}
              </div>
            )}

            {/* Connected Edges */}
            <div>
              <div className="mb-2 flex items-center gap-1.5 text-[11px] font-medium uppercase tracking-[0.08em] text-[#9AA4B2]">
                <Layers className="h-3.5 w-3.5 text-[#4F8CFF]" />
                {t("SecondBrain.graphEdgesLabel")} ({connectedEdges.length})
              </div>
              <div className="max-h-44 space-y-1.5 overflow-y-auto pr-1">
                {connectedEdges.slice(0, 12).map((e) => {
                  const otherId = e.source_id === selectedNode.id ? e.target_id : e.source_id;
                  const other = posMap.get(otherId);
                  return (
                    <button
                      key={e.id}
                      type="button"
                      onClick={() => other && setSelectedNodeId(other.id)}
                      className="flex w-full items-center justify-between rounded-md border border-white/[0.05] bg-[#0B0F17] px-2.5 py-1.5 text-left text-xs hover:border-[#4F8CFF]/40"
                    >
                      <span className="truncate text-[#E6EDF3]">{other?.label || otherId}</span>
                      <span className="ml-2 shrink-0 font-mono text-[10px] text-[#9AA4B2]">{e.relation}</span>
                    </button>
                  );
                })}
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
