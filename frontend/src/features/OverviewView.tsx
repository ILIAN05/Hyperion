import React from "react";
import { StatusBadge } from "../components/StatusBadge";
import type { DashboardSummary, WorkspaceSection } from "../types/api";

interface OverviewViewProps {
  dashboard: DashboardSummary | null;
  onSelectEntity: (entityId: string, navigateTo?: WorkspaceSection) => void;
  onNavigate: (section: WorkspaceSection) => void;
}

export const OverviewView: React.FC<OverviewViewProps> = ({
  dashboard,
  onSelectEntity,
  onNavigate,
}) => {
  if (!dashboard) {
    return (
      <div className="ife-page">
        <div className="ife-muted">Loading Intelligence Fusion Engine summary from backend…</div>
      </div>
    );
  }

  return (
    <div className="ife-page" id="ife-overview-page">
      <div className="ife-page-header">
        <div>
          <h2 className="ife-page-title">{dashboard.scenario_name}</h2>
          <p className="ife-page-subtitle">{dashboard.synthetic_notice}</p>
        </div>
        <div className="ife-toolbar">
          <button
            type="button"
            className="ife-btn primary"
            onClick={() => onNavigate("globe")}
          >
            Open 3D Globe
          </button>
          <button
            type="button"
            className="ife-btn"
            onClick={() => onNavigate("graph")}
          >
            Open Knowledge Graph
          </button>
          <button
            type="button"
            className="ife-btn danger"
            onClick={() => onNavigate("verification")}
          >
            Review Contradictions ({dashboard.contradicted_claims_count})
          </button>
        </div>
      </div>

      <div className="ife-brief-box">{dashboard.situation_brief}</div>

      <div className="ife-kpi-strip">
        <div className="ife-kpi-box">
          <div className="ife-kpi-label">World Entities</div>
          <div className="ife-kpi-value">{dashboard.totals.entities ?? 0}</div>
        </div>
        <div className="ife-kpi-box">
          <div className="ife-kpi-label">Registered Sources</div>
          <div className="ife-kpi-value">
            {dashboard.totals.sources ?? 0}{" "}
            <span className="ife-muted" style={{ fontSize: "11px" }}>
              ({dashboard.derived_sources_count} derived)
            </span>
          </div>
        </div>
        <div className="ife-kpi-box">
          <div className="ife-kpi-label">Observations</div>
          <div className="ife-kpi-value">{dashboard.totals.observations ?? 0}</div>
        </div>
        <div className="ife-kpi-box">
          <div className="ife-kpi-label">Evaluated Claims</div>
          <div className="ife-kpi-value">{dashboard.totals.claims ?? 0}</div>
        </div>
        <div className="ife-kpi-box">
          <div className="ife-kpi-label">Contradictions</div>
          <div className="ife-kpi-value" style={{ color: "var(--red-fg)" }}>
            {dashboard.contradicted_claims_count}
          </div>
        </div>
        <div className="ife-kpi-box">
          <div className="ife-kpi-label">Stale / Ambiguous</div>
          <div className="ife-kpi-value" style={{ color: "var(--amber-fg)" }}>
            {dashboard.stale_claims_count} / {dashboard.pending_ambiguous_matches_count}
          </div>
        </div>
      </div>

      <div className="ife-grid-2">
        <section className="ife-panel">
          <div className="ife-panel-header">
            <h3 className="ife-panel-title">Unresolved Contradictions Requiring Review</h3>
            <button
              type="button"
              className="ife-btn sm"
              onClick={() => onNavigate("verification")}
            >
              Verification Workspace →
            </button>
          </div>
          {dashboard.priority_contradictions.length === 0 ? (
            <div className="ife-muted">No unresolved contradictions detected.</div>
          ) : (
            <div style={{ display: "flex", flexDirection: "column", gap: "8px" }}>
              {dashboard.priority_contradictions.map((clm) => (
                <div
                  key={clm.id}
                  style={{
                    background: "var(--bg-elevated)",
                    border: "1px solid var(--red-border)",
                    borderRadius: "4px",
                    padding: "9px 10px",
                    cursor: "pointer",
                  }}
                  onClick={() => onSelectEntity(clm.subject_entity_id, "verification")}
                >
                  <div
                    style={{
                      display: "flex",
                      justifyContent: "space-between",
                      alignItems: "center",
                    }}
                  >
                    <strong>
                      {clm.subject_entity_name || clm.subject_entity_id} ·{" "}
                      <span className="ife-mono">
                        {clm.predicate} = {clm.object_value}
                        {clm.unit ? ` ${clm.unit}` : ""}
                      </span>
                    </strong>
                    <StatusBadge status={clm.verification_status} />
                  </div>
                  <div className="ife-secondary" style={{ marginTop: "4px", fontSize: "11.5px" }}>
                    {clm.explanation}
                  </div>
                </div>
              ))}
            </div>
          )}
        </section>

        <section className="ife-panel">
          <div className="ife-panel-header">
            <h3 className="ife-panel-title">Active Flood &amp; Infrastructure Events</h3>
            <button
              type="button"
              className="ife-btn sm"
              onClick={() => onNavigate("events")}
            >
              All Events →
            </button>
          </div>
          <div style={{ display: "flex", flexDirection: "column", gap: "8px" }}>
            {dashboard.recent_events.map((ev) => (
              <div
                key={ev.id}
                style={{
                  borderBottom: "1px solid var(--border-hairline)",
                  paddingBottom: "7px",
                  cursor: "pointer",
                }}
                onClick={() => {
                  if (ev.entity_ids.length > 0) onSelectEntity(ev.entity_ids[0]);
                }}
              >
                <div style={{ display: "flex", justifyContent: "space-between", gap: "8px" }}>
                  <strong>{ev.title}</strong>
                  <StatusBadge status={ev.verification_status} />
                </div>
                <div className="ife-mono ife-muted">
                  {ev.start_time.slice(0, 16).replace("T", " ")}Z · {ev.event_type} · Entities:{" "}
                  {ev.entity_ids.join(", ")}
                </div>
                <div className="ife-secondary" style={{ marginTop: "3px", fontSize: "11.5px" }}>
                  {ev.description}
                </div>
              </div>
            ))}
          </div>
        </section>
      </div>

      <div className="ife-grid-2">
        <section className="ife-panel">
          <div className="ife-panel-header">
            <h3 className="ife-panel-title">Claims by Verification Status</h3>
          </div>
          <table className="ife-table">
            <thead>
              <tr>
                <th>Verification Status</th>
                <th>Claim Count</th>
              </tr>
            </thead>
            <tbody>
              {Object.entries(dashboard.claims_by_status).map(([st, cnt]) => (
                <tr key={st}>
                  <td>
                    <StatusBadge status={st} />
                  </td>
                  <td className="ife-mono">{cnt}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>

        <section className="ife-panel">
          <div className="ife-panel-header">
            <h3 className="ife-panel-title">Entities by Domain Type</h3>
          </div>
          <table className="ife-table">
            <thead>
              <tr>
                <th>Entity Type</th>
                <th>Count</th>
              </tr>
            </thead>
            <tbody>
              {Object.entries(dashboard.entities_by_type).map(([tp, cnt]) => (
                <tr key={tp}>
                  <td className="ife-mono">{tp}</td>
                  <td className="ife-mono">{cnt}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      </div>
    </div>
  );
};
