import React, { useEffect, useRef, useState } from "react";
import cytoscape, { type Core, type ElementDefinition } from "cytoscape";
import { apiClient } from "../services/apiClient";
import type { GraphNode, GraphPayload, WorkspaceSection } from "../types/api";

interface KnowledgeGraphViewProps {
  selectedEntityId: string | null;
  onSelectEntity: (entityId: string, navigateTo?: WorkspaceSection) => void;
}

function nodeBorderColor(node: GraphNode): string {
  if (node.node_kind === "SOURCE") {
    return node.metadata.is_derived ? "#fbbf24" : "#38bdf8";
  }
  const st = node.verification_status;
  if (st === "CONTRADICTED") return "#f87171";
  if (st === "SUPPORTED") return "#2dd4bf";
  if (st === "UNCERTAIN" || st === "UNREVIEWED") return "#fbbf24";
  return "#64748b";
}

export const KnowledgeGraphView: React.FC<KnowledgeGraphViewProps> = ({
  selectedEntityId,
  onSelectEntity,
}) => {
  const hostRef = useRef<HTMLDivElement | null>(null);
  const cyRef = useRef<Core | null>(null);

  const [graphData, setGraphData] = useState<GraphPayload>({ nodes: [], edges: [] });
  const [focusMode, setFocusMode] = useState<boolean>(false);
  const [includeSources, setIncludeSources] = useState<boolean>(true);
  const [includeClaims, setIncludeClaims] = useState<boolean>(true);
  const [statusFilter, setStatusFilter] = useState<string>("");
  const [layoutName, setLayoutName] = useState<"cose" | "breadthfirst" | "circle">("cose");
  const [selectedNodeInfo, setSelectedNodeInfo] = useState<GraphNode | null>(null);
  const [loading, setLoading] = useState<boolean>(false);

  useEffect(() => {
    setLoading(true);
    apiClient
      .getGraph({
        focus_entity_id: focusMode && selectedEntityId ? selectedEntityId : null,
        include_sources: includeSources,
        include_claims: includeClaims,
        verification_status: statusFilter || undefined,
      })
      .then((payload) => setGraphData(payload))
      .finally(() => setLoading(false));
  }, [focusMode, selectedEntityId, includeSources, includeClaims, statusFilter]);

  useEffect(() => {
    if (!hostRef.current) return;

    const elements: ElementDefinition[] = [
      ...graphData.nodes.map((n) => ({
        data: {
          id: n.id,
          label: n.label,
          node_kind: n.node_kind,
          sub_type: n.sub_type,
          entity_id: n.entity_id,
          borderColor: nodeBorderColor(n),
          isDerived: Boolean(n.metadata.is_derived),
          isSelectedEntity: n.entity_id !== null && n.entity_id === selectedEntityId,
          rawNode: n,
        },
      })),
      ...graphData.edges.map((e) => ({
        data: {
          id: e.id,
          source: e.source,
          target: e.target,
          label: e.label,
          edge_kind: e.edge_kind,
        },
      })),
    ];

    if (cyRef.current) {
      cyRef.current.destroy();
      cyRef.current = null;
    }

    const cy = cytoscape({
      container: hostRef.current,
      elements,
      minZoom: 0.25,
      maxZoom: 3.2,
      wheelSensitivity: 0.25,
      style: [
        {
          selector: "node",
          style: {
            label: "data(label)",
            color: "#e2e8f0",
            "font-size": "10px",
            "font-family": "Inter, sans-serif",
            "text-valign": "bottom",
            "text-margin-y": 6,
            "text-wrap": "wrap",
            "text-max-width": "130px",
            "background-color": "#131d2b",
            "border-width": 2,
            "border-color": (ele) => String(ele.data("borderColor") || "#64748b"),
          },
        },
        {
          selector: 'node[node_kind = "ENTITY"]',
          style: {
            shape: "round-rectangle",
            width: 34,
            height: 26,
            "background-color": "#16263b",
            "font-weight": "bold",
          },
        },
        {
          selector: 'node[node_kind = "CLAIM"]',
          style: {
            shape: "diamond",
            width: 24,
            height: 24,
            "background-color": "#1a202c",
            "font-size": "9px",
          },
        },
        {
          selector: 'node[node_kind = "SOURCE"]',
          style: {
            shape: "hexagon",
            width: 28,
            height: 28,
            "background-color": "#111827",
          },
        },
        {
          selector: "node[?isDerived]",
          style: {
            "border-style": "dashed",
          },
        },
        {
          selector: "node[?isSelectedEntity]",
          style: {
            "border-width": 4,
            "overlay-color": "#38bdf8",
            "overlay-opacity": 0.14,
            "overlay-padding": 5,
          },
        },
        {
          selector: "edge",
          style: {
            width: 1.5,
            "curve-style": "bezier",
            "target-arrow-shape": "triangle",
            "arrow-scale": 0.85,
            "line-color": "#334155",
            "target-arrow-color": "#334155",
            label: "data(label)",
            "font-size": "8px",
            color: "#94a3b8",
            "text-rotation": "autorotate",
            "text-background-color": "#080c12",
            "text-background-opacity": 0.85,
            "text-background-padding": "2px",
          },
        },
        {
          selector: 'edge[edge_kind = "RELATIONSHIP"]',
          style: {
            "line-color": "#38bdf8",
            "target-arrow-color": "#38bdf8",
            width: 2,
          },
        },
        {
          selector: 'edge[edge_kind = "EVIDENCE_SUPPORTS"]',
          style: {
            "line-color": "#2dd4bf",
            "target-arrow-color": "#2dd4bf",
          },
        },
        {
          selector: 'edge[edge_kind = "EVIDENCE_CONTRADICTS"]',
          style: {
            "line-color": "#f87171",
            "target-arrow-color": "#f87171",
            "line-style": "dashed",
            width: 2.2,
          },
        },
        {
          selector: 'edge[edge_kind = "DERIVED_FROM"]',
          style: {
            "line-color": "#fbbf24",
            "target-arrow-color": "#fbbf24",
            "line-style": "dotted",
            width: 2,
          },
        },
      ],
      layout: {
        name: layoutName,
        animate: false,
        padding: 40,
      },
    });

    cy.on("tap", "node", (evt) => {
      const rawNode = evt.target.data("rawNode") as GraphNode | undefined;
      if (rawNode) {
        setSelectedNodeInfo(rawNode);
        if (rawNode.entity_id) {
          onSelectEntity(rawNode.entity_id);
        }
      }
    });

    cyRef.current = cy;
    return () => {
      cy.destroy();
      cyRef.current = null;
    };
  }, [graphData, layoutName, selectedEntityId, onSelectEntity]);

  return (
    <div className="ife-viewport-wrap" id="ife-knowledge-graph-workspace">
      <div className="ife-viewport-overlay-top">
        <div className="ife-viewport-card">
          <div style={{ display: "flex", gap: "10px", alignItems: "center" }}>
            <strong>Knowledge &amp; Provenance Graph</strong>
            <span className="ife-mono ife-muted">
              {graphData.nodes.length} nodes · {graphData.edges.length} edges
              {loading ? " · syncing…" : ""}
            </span>
          </div>

          <div className="ife-toolbar" style={{ marginTop: "7px" }}>
            <label className="ife-mono ife-secondary">
              <input
                type="checkbox"
                checked={includeClaims}
                onChange={(e) => setIncludeClaims(e.target.checked)}
              />{" "}
              Claims
            </label>
            <label className="ife-mono ife-secondary">
              <input
                type="checkbox"
                checked={includeSources}
                onChange={(e) => setIncludeSources(e.target.checked)}
              />{" "}
              Sources &amp; Derivations
            </label>
            <label className="ife-mono ife-secondary">
              <input
                type="checkbox"
                checked={focusMode}
                disabled={!selectedEntityId}
                onChange={(e) => setFocusMode(e.target.checked)}
              />{" "}
              1-Hop Focus ({selectedEntityId || "none"})
            </label>

            <select
              className="ife-select"
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              aria-label="Filter graph by verification status"
            >
              <option value="">All Statuses</option>
              <option value="CONTRADICTED">CONTRADICTED</option>
              <option value="SUPPORTED">SUPPORTED</option>
              <option value="UNCERTAIN">UNCERTAIN</option>
              <option value="UNREVIEWED">UNREVIEWED</option>
            </select>

            <select
              className="ife-select"
              value={layoutName}
              onChange={(e) =>
                setLayoutName(e.target.value as "cose" | "breadthfirst" | "circle")
              }
              aria-label="Graph layout algorithm"
            >
              <option value="cose">Force-Directed (CoSE)</option>
              <option value="breadthfirst">Hierarchical Lineage</option>
              <option value="circle">Circular Ring</option>
            </select>

            <button
              type="button"
              className="ife-btn sm"
              onClick={() => cyRef.current?.fit(undefined, 38)}
            >
              Fit Graph
            </button>
          </div>
        </div>

        <div className="ife-viewport-card ife-mono" style={{ fontSize: "10.5px", maxWidth: "320px" }}>
          <div>[Rect] Entity · [Diamond] Claim · [Hex] Source</div>
          <div className="ife-muted" style={{ marginTop: "3px" }}>
            Dotted amber edges show source derivation (DERIVED_FROM); dashed red edges show
            contradicting evidence.
          </div>
          {selectedNodeInfo && (
            <div
              style={{
                marginTop: "6px",
                paddingTop: "6px",
                borderTop: "1px solid var(--border-hairline)",
              }}
            >
              Selected {selectedNodeInfo.node_kind}: <strong>{selectedNodeInfo.label}</strong> (
              {String(selectedNodeInfo.metadata.record_id || selectedNodeInfo.id)})
            </div>
          )}
        </div>
      </div>

      <div
        ref={hostRef}
        id="ife-cytoscape-canvas"
        style={{ width: "100%", flex: 1, minHeight: "480px", background: "#080c12" }}
      />
    </div>
  );
};
