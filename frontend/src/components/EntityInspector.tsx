import React from "react";
import type { EntityDetail, WorkspaceSection } from "../types/api";
import { StatusBadge } from "./StatusBadge";

interface EntityInspectorProps {
  entity: EntityDetail | null;
  loading: boolean;
  collapsed: boolean;
  onToggleCollapse: () => void;
  onSelectEntity: (entityId: string) => void;
  onNavigateWithEntity: (entityId: string, section: WorkspaceSection) => void;
}

export const EntityInspector: React.FC<EntityInspectorProps> = ({
  entity,
  loading,
  collapsed,
  onToggleCollapse,
  onSelectEntity,
  onNavigateWithEntity,
}) => {
  if (collapsed) {
    return (
      <aside className="ife-inspector collapsed" aria-label="Collapsed entity inspector">
        <div style={{ padding: "8px 4px", textAlign: "center" }}>
          <button
            id="ife-inspector-expand-btn"
            type="button"
            className="ife-btn sm"
            onClick={onToggleCollapse}
            title="Expand contextual entity inspector"
          >
            «
          </button>
        </div>
      </aside>
    );
  }

  return (
    <aside className="ife-inspector" id="ife-entity-inspector" aria-label="Contextual entity inspector">
      <div className="ife-inspector-header">
        <span className="ife-panel-title" style={{ margin: 0 }}>
          Entity &amp; Evidence Context
        </span>
        <button
          id="ife-inspector-collapse-btn"
          type="button"
          className="ife-btn sm"
          onClick={onToggleCollapse}
          title="Collapse inspector"
        >
          »
        </button>
      </div>

      <div className="ife-inspector-body">
        {loading ? (
          <div className="ife-muted">Loading entity provenance…</div>
        ) : !entity ? (
          <div className="ife-muted">
            Select any entity on the Globe, Knowledge Graph, World Model, Events, or Timeline to
            inspect its claims, raw vs normalised observations, and source lineage.
          </div>
        ) : (
          <>
            <div>
              <div style={{ display: "flex", justifyContent: "space-between", gap: "8px" }}>
                <span className="ife-mono ife-muted">
                  {entity.id} · {entity.entity_type}
                </span>
                <StatusBadge status={entity.primary_verification_status} />
              </div>
              <h2 style={{ margin: "4px 0 6px", fontSize: "15px" }}>{entity.name}</h2>
              <p className="ife-secondary" style={{ margin: "0 0 8px", fontSize: "12px" }}>
                {entity.description}
              </p>
              {entity.centroid_lat !== null && entity.centroid_lon !== null && (
                <div className="ife-mono ife-muted" style={{ marginBottom: "8px" }}>
                  WGS84: {entity.centroid_lat.toFixed(5)}°N, {entity.centroid_lon.toFixed(5)}°E
                </div>
              )}
              <div className="ife-toolbar">
                <button
                  type="button"
                  className="ife-btn primary sm"
                  onClick={() => onNavigateWithEntity(entity.id, "globe")}
                >
                  Fly to Globe
                </button>
                <button
                  type="button"
                  className="ife-btn sm"
                  onClick={() => onNavigateWithEntity(entity.id, "graph")}
                >
                  Focus Graph
                </button>
                <button
                  type="button"
                  className="ife-btn sm"
                  onClick={() => onNavigateWithEntity(entity.id, "verification")}
                >
                  Verify Claims
                </button>
              </div>
            </div>

            <div className={`ife-brief-box ${entity.has_contradiction ? "alert" : ""}`}>
              {entity.deterministic_summary}
            </div>

            <div>
              <div className="ife-panel-title" style={{ marginBottom: "6px" }}>
                Claims ({entity.claims.length})
              </div>
              {entity.claims.length === 0 ? (
                <div className="ife-muted">No claims recorded.</div>
              ) : (
                <div style={{ display: "flex", flexDirection: "column", gap: "8px" }}>
                  {entity.claims.map((clm) => (
                    <div
                      key={clm.id}
                      style={{
                        background: "var(--bg-elevated)",
                        border: "1px solid var(--border-hairline)",
                        borderRadius: "4px",
                        padding: "8px",
                      }}
                    >
                      <div
                        style={{
                          display: "flex",
                          justifyContent: "space-between",
                          alignItems: "center",
                          gap: "6px",
                        }}
                      >
                        <span className="ife-mono">
                          <strong>{clm.predicate}</strong> = {clm.object_value}
                          {clm.unit ? ` ${clm.unit}` : ""}
                        </span>
                        <StatusBadge status={clm.verification_status} stale={clm.is_stale} />
                      </div>
                      <div className="ife-mono ife-muted" style={{ marginTop: "3px" }}>
                        {clm.id} · v{clm.version} · {clm.independent_support_count} ind. root
                        source(s)
                      </div>
                      {clm.valid_from && (
                        <div className="ife-mono ife-muted">
                          Valid: {clm.valid_from.slice(0, 16).replace("T", " ")}Z →{" "}
                          {clm.valid_to ? `${clm.valid_to.slice(0, 16).replace("T", " ")}Z` : "open"}
                        </div>
                      )}
                      <div
                        className="ife-secondary"
                        style={{ marginTop: "5px", fontSize: "11.5px" }}
                      >
                        {clm.explanation}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>

            <div>
              <div className="ife-panel-title" style={{ marginBottom: "6px" }}>
                Observations — Raw vs Normalised ({entity.observations.length})
              </div>
              <div style={{ display: "flex", flexDirection: "column", gap: "6px" }}>
                {entity.observations.slice(0, 8).map((obs) => (
                  <div
                    key={obs.id}
                    style={{
                      borderBottom: "1px solid var(--border-hairline)",
                      paddingBottom: "6px",
                      fontSize: "11.5px",
                    }}
                  >
                    <div style={{ display: "flex", justifyContent: "space-between" }}>
                      <span className="ife-mono">
                        {obs.observed_property}:{" "}
                        <strong>
                          {obs.observed_value}
                          {obs.measurement_unit ? ` ${obs.measurement_unit}` : ""}
                        </strong>
                      </span>
                      <span className="ife-mono ife-muted">{obs.source_id}</span>
                    </div>
                    {obs.raw_value !== null && (
                      <div className="ife-mono ife-muted">
                        Raw input: &ldquo;{obs.raw_value}
                        {obs.raw_unit ? ` ${obs.raw_unit}` : ""}&rdquo; ({obs.raw_property})
                      </div>
                    )}
                    <div className="ife-mono ife-muted">
                      Obs: {obs.observed_at.slice(0, 16).replace("T", " ")}Z · Ing:{" "}
                      {obs.ingested_at.slice(0, 16).replace("T", " ")}Z
                    </div>
                  </div>
                ))}
              </div>
            </div>

            <div>
              <div className="ife-panel-title" style={{ marginBottom: "6px" }}>
                Related Entities ({entity.relationships.length})
              </div>
              {entity.relationships.length === 0 ? (
                <div className="ife-muted">No structural relationships recorded.</div>
              ) : (
                <div style={{ display: "flex", flexDirection: "column", gap: "4px" }}>
                  {entity.relationships.map((rel) => {
                    const isOutgoing = rel.source_entity_id === entity.id;
                    const peerId = isOutgoing ? rel.target_entity_id : rel.source_entity_id;
                    const peerName =
                      (isOutgoing ? rel.target_entity_name : rel.source_entity_name) || peerId;
                    return (
                      <button
                        key={rel.id}
                        type="button"
                        className="ife-search-item"
                        style={{ border: "1px solid var(--border-hairline)" }}
                        onClick={() => onSelectEntity(peerId)}
                      >
                        <span>
                          <span className="ife-mono ife-muted">
                            {isOutgoing ? `${rel.relationship_type} →` : `← ${rel.relationship_type}`}
                          </span>{" "}
                          {peerName}
                        </span>
                        <span className="ife-mono ife-muted">{peerId}</span>
                      </button>
                    );
                  })}
                </div>
              )}
            </div>
          </>
        )}
      </div>
    </aside>
  );
};
