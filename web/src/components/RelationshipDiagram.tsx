import { useEffect, useMemo, useState } from "react";
import {
  Background,
  Controls,
  Handle,
  MarkerType,
  MiniMap,
  Position,
  ReactFlow,
  useReactFlow,
  type Edge,
  type Node,
  type NodeProps,
} from "@xyflow/react";
import { AlertTriangle, EyeOff, KeyRound, Link2Off, X } from "lucide-react";
import type { GraphEdge, GraphNode, ModelGraph, TableRole } from "../types";
import {
  formatBytes,
  formatCardinalityShort,
  formatNumber,
  roleLabel,
  severityClass,
  severityLabelFromNumber,
} from "../format";

interface RelationshipDiagramProps {
  graph: ModelGraph;
}

type TableNodeData = GraphNode & Record<string, unknown>;
type FlowTableNode = Node<TableNodeData, "tableNode">;

const ROLE_STYLES: Record<TableRole, { border: string; badgeBg: string; badgeText: string }> = {
  fact: {
    border: "var(--color-brand)",
    badgeBg: "var(--color-brand-soft)",
    badgeText: "var(--color-brand)",
  },
  dimension: {
    border: "var(--color-info)",
    badgeBg: "var(--color-info-soft)",
    badgeText: "var(--color-info)",
  },
  disconnected: {
    border: "var(--color-warn)",
    badgeBg: "var(--color-warn-soft)",
    badgeText: "var(--color-warn)",
  },
  measures: {
    border: "var(--color-good)",
    badgeBg: "var(--color-good-soft)",
    badgeText: "var(--color-good)",
  },
  auto_date: {
    border: "var(--color-border-strong)",
    badgeBg: "var(--color-surface-subtle)",
    badgeText: "var(--color-text-muted)",
  },
};

function TableNodeComponent({ data }: NodeProps<FlowTableNode>) {
  const style = ROLE_STYLES[data.role];
  const keys = data.key_columns.slice(0, 2);
  const fks = data.foreign_key_columns.slice(0, 2);

  return (
    <div
      className="w-60 rounded-xl border-2 p-3 shadow-sm"
      style={{
        backgroundColor: "var(--color-surface)",
        borderColor: style.border,
        color: "var(--color-text)",
      }}
    >
      <Handle
        id="left-target"
        type="target"
        position={Position.Left}
        style={{ background: style.border, border: "none", width: 8, height: 8 }}
      />
      <Handle
        id="left-source"
        type="source"
        position={Position.Left}
        style={{ background: style.border, border: "none", width: 8, height: 8 }}
      />
      <Handle
        id="right-source"
        type="source"
        position={Position.Right}
        style={{ background: style.border, border: "none", width: 8, height: 8 }}
      />
      <Handle
        id="right-target"
        type="target"
        position={Position.Right}
        style={{ background: style.border, border: "none", width: 8, height: 8 }}
      />

      <div className="mb-1.5 flex items-start justify-between gap-2">
        <div className="min-w-0">
          <div className="truncate text-xs font-bold" title={data.name}>
            {data.name}
          </div>
          <div className="mt-1 flex flex-wrap items-center gap-1">
            <span
              className="rounded px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wide"
              style={{ backgroundColor: style.badgeBg, color: style.badgeText }}
            >
              {roleLabel(data.role)}
            </span>
            {data.is_hidden && (
              <span
                className="inline-flex items-center gap-0.5 rounded px-1 py-0.5 text-[10px]"
                style={{
                  backgroundColor: "var(--color-surface-subtle)",
                  color: "var(--color-text-muted)",
                }}
              >
                <EyeOff size={10} aria-hidden="true" />
                Hidden
              </span>
            )}
            {data.is_disconnected && (
              <Link2Off
                size={12}
                aria-label="Disconnected table"
                style={{ color: "var(--color-warn)" }}
              />
            )}
          </div>
        </div>

        {data.finding_count > 0 && (
          <span
            className={`sev-badge shrink-0 ${severityClass(data.max_severity ?? 0)}`}
            style={{ fontSize: "10px", padding: "0.2rem 0.45rem" }}
            title={`${data.finding_count} finding(s), max ${severityLabelFromNumber(data.max_severity)}`}
          >
            {data.finding_count}
          </span>
        )}
      </div>

      <div
        className="mt-2 grid grid-cols-3 gap-1 border-t pt-2 text-[10px] tabular-nums"
        style={{ borderColor: "var(--color-border)", color: "var(--color-text-muted)" }}
      >
        <div>
          <strong style={{ color: "var(--color-text)" }}>{data.column_count}</strong> cols
        </div>
        <div>
          <strong style={{ color: "var(--color-text)" }}>{data.measure_count}</strong> meas
        </div>
        <div className="text-right">
          <strong style={{ color: "var(--color-text)" }}>
            {data.row_count !== null ? formatNumber(data.row_count) : "—"}
          </strong>{" "}
          rows
        </div>
      </div>

      {data.total_bytes > 0 && (
        <div
          className="mt-1 text-[10px] tabular-nums"
          style={{ color: "var(--color-text-muted)" }}
        >
          Memory: <strong style={{ color: "var(--color-text)" }}>{formatBytes(data.total_bytes)}</strong>
          {data.calculated_column_count > 0 && (
            <span> · {data.calculated_column_count} calc col(s)</span>
          )}
        </div>
      )}

      {(keys.length > 0 || fks.length > 0) && (
        <div
          className="mt-2 flex flex-wrap gap-1 border-t pt-1.5"
          style={{ borderColor: "var(--color-border)" }}
        >
          {keys.map((col) => (
            <span
              key={`pk-${col}`}
              className="inline-flex max-w-full items-center gap-0.5 truncate rounded px-1.5 py-0.5 font-mono text-[10px]"
              style={{
                backgroundColor: "var(--color-info-soft)",
                color: "var(--color-info)",
              }}
              title={`Key: ${col}`}
            >
              <KeyRound size={9} aria-hidden="true" />
              {col}
            </span>
          ))}
          {fks.map((col) => (
            <span
              key={`fk-${col}`}
              className="max-w-full truncate rounded px-1.5 py-0.5 font-mono text-[10px]"
              style={{
                backgroundColor: "var(--color-surface-subtle)",
                color: "var(--color-text-muted)",
              }}
              title={`Foreign key: ${col}`}
            >
              FK:{col}
            </span>
          ))}
        </div>
      )}
    </div>
  );
}

const NODE_TYPES = { tableNode: TableNodeComponent };

function FitViewSync({ trigger }: { trigger: string }) {
  const { fitView } = useReactFlow();
  useEffect(() => {
    const id = window.requestAnimationFrame(() => {
      void fitView({ padding: 0.16, duration: 220 });
    });
    return () => window.cancelAnimationFrame(id);
  }, [fitView, trigger]);
  return null;
}

function computeLayeredLayout(nodes: GraphNode[]): Map<string, { x: number; y: number }> {
  const positions = new Map<string, { x: number; y: number }>();

  const facts = nodes.filter((n) => n.role === "fact");
  const dims = nodes.filter((n) => n.role === "dimension");
  const bottom = nodes.filter((n) => n.role === "disconnected" || n.role === "measures");
  const autoDates = nodes.filter((n) => n.role === "auto_date");

  const colGapX = 330;
  const rowGapY = 185;

  const leftDims: GraphNode[] = [];
  const rightDims: GraphNode[] = [];
  dims.forEach((dim, idx) => {
    if (idx % 2 === 0) leftDims.push(dim);
    else rightDims.push(dim);
  });

  const centerX = colGapX + 40;
  const maxMainRows = Math.max(facts.length, leftDims.length, rightDims.length, 1);

  leftDims.forEach((n, idx) => {
    positions.set(n.id, { x: 20, y: idx * rowGapY + 20 });
  });

  const factOffsetY = ((maxMainRows - facts.length) * rowGapY) / 2;
  facts.forEach((n, idx) => {
    positions.set(n.id, { x: centerX, y: Math.max(20, factOffsetY + idx * rowGapY + 20) });
  });

  rightDims.forEach((n, idx) => {
    positions.set(n.id, { x: centerX + colGapX, y: idx * rowGapY + 20 });
  });

  let nextRowY = maxMainRows * rowGapY + 50;
  const bottomCols = 3;
  bottom.forEach((n, idx) => {
    const col = idx % bottomCols;
    const row = Math.floor(idx / bottomCols);
    positions.set(n.id, { x: 20 + col * 290, y: nextRowY + row * 170 });
  });

  if (bottom.length > 0) {
    nextRowY += Math.ceil(bottom.length / bottomCols) * 170 + 30;
  }

  autoDates.forEach((n, idx) => {
    const col = idx % bottomCols;
    const row = Math.floor(idx / bottomCols);
    positions.set(n.id, { x: 20 + col * 290, y: nextRowY + row * 165 });
  });

  return positions;
}

export function RelationshipDiagram({ graph }: RelationshipDiagramProps) {
  const [hideAutoDate, setHideAutoDate] = useState(false);
  const [selectedEdge, setSelectedEdge] = useState<GraphEdge | null>(null);

  const autoDateCount = useMemo(
    () => graph.nodes.filter((n) => n.is_auto_date).length,
    [graph.nodes]
  );

  const { flowNodes, flowEdges, issueEdgeCount } = useMemo(() => {
    const visibleNodes = hideAutoDate
      ? graph.nodes.filter((n) => !n.is_auto_date)
      : graph.nodes;
    const visibleIds = new Set(visibleNodes.map((n) => n.id));
    const positions = computeLayeredLayout(visibleNodes);

    const fNodes: FlowTableNode[] = visibleNodes.map((node) => ({
      id: node.id,
      type: "tableNode",
      position: positions.get(node.id) ?? { x: 0, y: 0 },
      data: { ...node },
    }));

    const visibleEdges = graph.edges.filter(
      (e) => visibleIds.has(e.from_table) && visibleIds.has(e.to_table)
    );

    const fEdges: Edge[] = visibleEdges.map((edge) => {
      const stroke = edge.has_issue
        ? "var(--color-critical)"
        : edge.is_active
          ? "var(--color-brand)"
          : "var(--color-border-strong)";

      const cardLabel = formatCardinalityShort(edge.cardinality);
      const cfLabel = edge.is_bidirectional ? " · Both" : "";
      const srcPos = positions.get(edge.from_table);
      const tgtPos = positions.get(edge.to_table);
      const targetIsLeft = srcPos && tgtPos && tgtPos.x < srcPos.x;

      return {
        id: edge.id,
        source: edge.from_table,
        target: edge.to_table,
        sourceHandle: targetIsLeft ? "left-source" : "right-source",
        targetHandle: targetIsLeft ? "right-target" : "left-target",
        label: `${cardLabel}${cfLabel}`,
        animated: edge.is_bidirectional && edge.is_active,
        style: {
          stroke,
          strokeWidth: edge.has_issue ? 2.5 : 1.75,
          strokeDasharray: !edge.is_active || edge.is_many_to_many ? "6 4" : undefined,
        },
        markerEnd: {
          type: MarkerType.ArrowClosed,
          color: stroke,
        },
        labelStyle: {
          fill: edge.has_issue ? "var(--color-critical)" : "var(--color-text)",
          fontSize: 10,
          fontWeight: 600,
        },
        labelBgStyle: {
          fill: "var(--color-surface)",
          fillOpacity: 0.92,
        },
        labelBgPadding: [4, 2] as [number, number],
        labelBgBorderRadius: 4,
      };
    });

    return {
      flowNodes: fNodes,
      flowEdges: fEdges,
      issueEdgeCount: visibleEdges.filter((e) => e.has_issue).length,
    };
  }, [graph, hideAutoDate]);

  useEffect(() => {
    setSelectedEdge((current) => {
      if (!current) return null;
      return flowEdges.some((edge) => edge.id === current.id) ? current : null;
    });
  }, [flowEdges]);

  const fitTrigger = `${hideAutoDate}-${graph.nodes.length}-${graph.edges.length}`;

  return (
    <div className="space-y-3">
      <div className="surface-card flex flex-wrap items-center justify-between gap-3 px-4 py-3 text-xs">
        <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
          <span className="inline-flex items-center gap-1.5">
            <span
              className="inline-block h-2.5 w-2.5 rounded-sm"
              style={{ backgroundColor: "var(--color-brand)" }}
            />
            Fact
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span
              className="inline-block h-2.5 w-2.5 rounded-sm"
              style={{ backgroundColor: "var(--color-info)" }}
            />
            Dimension
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span
              className="inline-block h-2.5 w-2.5 rounded-sm"
              style={{ backgroundColor: "var(--color-warn)" }}
            />
            Disconnected
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span
              className="inline-block h-2.5 w-2.5 rounded-sm"
              style={{ backgroundColor: "var(--color-good)" }}
            />
            Measures
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span
              className="inline-block h-0.5 w-5"
              style={{ backgroundColor: "var(--color-critical)" }}
            />
            Issue ({issueEdgeCount})
          </span>
        </div>

        {autoDateCount > 0 && (
          <label className="inline-flex cursor-pointer items-center gap-2 font-medium">
            <input
              type="checkbox"
              checked={hideAutoDate}
              onChange={(event) => setHideAutoDate(event.target.checked)}
            />
            Hide auto-date tables ({autoDateCount})
          </label>
        )}
      </div>

      <div className="ma-flow-container relative">
        <ReactFlow
          nodes={flowNodes}
          edges={flowEdges}
          nodeTypes={NODE_TYPES}
          fitView
          fitViewOptions={{ padding: 0.16 }}
          onlyRenderVisibleElements
          minZoom={0.15}
          maxZoom={1.75}
          nodesDraggable
          nodesConnectable={false}
          elementsSelectable
          onEdgeClick={(_, edge) => {
            const match = graph.edges.find((e) => e.id === edge.id) ?? null;
            setSelectedEdge(match);
          }}
          onPaneClick={() => setSelectedEdge(null)}
        >
          <FitViewSync trigger={fitTrigger} />
          <Background gap={20} size={1} color="var(--color-border)" />
          <Controls showInteractive={false} />
          <MiniMap
            pannable
            zoomable
            nodeColor={(n) => {
              const role = (n.data as TableNodeData).role;
              if (role === "fact") return "var(--color-brand)";
              if (role === "dimension") return "var(--color-info)";
              if (role === "disconnected") return "var(--color-warn)";
              if (role === "measures") return "var(--color-good)";
              return "var(--color-border-strong)";
            }}
          />
        </ReactFlow>

        {selectedEdge && (
          <div
            className="surface-card absolute bottom-3 left-3 z-10 w-80 max-w-[calc(100%-1.5rem)] p-3.5 shadow-lg"
            role="region"
            aria-label="Selected relationship details"
          >
            <div className="mb-2 flex items-start justify-between gap-2">
              <div className="text-xs font-semibold">Relationship Details</div>
              <button
                type="button"
                aria-label="Close relationship details"
                onClick={() => setSelectedEdge(null)}
                className="rounded p-0.5 cursor-pointer"
                style={{ color: "var(--color-text-muted)" }}
              >
                <X size={14} aria-hidden="true" />
              </button>
            </div>
            <div className="space-y-1 font-mono text-[11px] break-all">
              <div>
                {selectedEdge.from_table}[{selectedEdge.from_column}]
              </div>
              <div style={{ color: "var(--color-text-muted)" }}>→</div>
              <div>
                {selectedEdge.to_table}[{selectedEdge.to_column}]
              </div>
            </div>
            <div
              className="mt-2.5 flex flex-wrap gap-1.5 text-[11px]"
              style={{ color: "var(--color-text-muted)" }}
            >
              <span className="surface-subtle px-2 py-0.5">
                {selectedEdge.cardinality ?? "Unknown cardinality"}
              </span>
              <span className="surface-subtle px-2 py-0.5">
                Filter: {selectedEdge.cross_filtering ?? "Unknown"}
              </span>
              <span className="surface-subtle px-2 py-0.5">
                {selectedEdge.is_active ? "Active" : "Inactive"}
              </span>
            </div>
            {selectedEdge.has_issue && (
              <div
                className="mt-2.5 flex items-center gap-1.5 rounded-md px-2 py-1.5 text-[11px] font-medium"
                style={{
                  backgroundColor: "var(--color-critical-soft)",
                  color: "var(--color-critical)",
                }}
              >
                <AlertTriangle size={13} aria-hidden="true" />
                <span>
                  {selectedEdge.is_bidirectional && selectedEdge.is_many_to_many
                    ? "Bidirectional many-to-many relationship"
                    : selectedEdge.is_bidirectional
                      ? "Bidirectional cross-filter"
                      : "Many-to-many relationship"}
                </span>
              </div>
            )}
          </div>
        )}
      </div>

      <p className="m-0 px-1 text-xs" style={{ color: "var(--color-text-muted)" }}>
        Drag nodes to rearrange, scroll to zoom, or click any relationship line to inspect its join
        keys and filter direction.
      </p>
    </div>
  );
}
