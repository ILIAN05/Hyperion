import React, { useEffect, useState } from "react";
import { StatusBadge } from "../components/StatusBadge";
import { apiClient } from "../services/apiClient";
import type { TimelineEntry, WorkspaceSection } from "../types/api";

interface TimelineViewProps {
  compact?: boolean;
  selectedEntityId: string | null;
  refreshToken: number;
  onSelectEntity: (entityId: string, navigateTo?: WorkspaceSection) => void;
}

export const TimelineView: React.FC<TimelineViewProps> = ({
  compact = false,
  selectedEntityId,
  refreshToken,
  onSelectEntity,
}) => {
  const [entries, setEntries] = useState<TimelineEntry[]>([]);
  const [entryKind, setEntryKind] = useState<string>("");
  const [sortBy, setSortBy] = useState<"observed" | "ingested">("observed");
  const [scopeToSelected, setScopeToSelected] = useState<boolean>(false);

  useEffect(() => {
    apiClient
      .getTimeline({
        entry_kind: entryKind || undefined,
        entity_id: scopeToSelected && selectedEntityId ? selectedEntityId : undefined,
        sort_by: sortBy,
        limit: compact ? 25 : 180,
      })
      .then(setEntries)
      .catch(() => setEntries([]));
  }, [entryKind, sortBy, scopeToSelected, selectedEntityId, compact, refreshToken]);

  const computeLagMinutes = (obs: string | null, ing: string | null): string | null => {
    if (!obs || !ing) return null;
    const diffMin = Math.round((Date.parse(ing) - Date.parse(obs)) / 60000);
    if (Number.isNaN(diffMin)) return null;
    return diffMin >= 0 ? `+${diffMin}m lag` : `${diffMin}m`;
  };

  if (compact) {
    return (
      <div>
        <div className="ife-toolbar" style={{ marginBottom: "6px" }}>
          <select
            className="ife-select"
            value={sortBy}
            onChange={(e) => setSortBy(e.target.value as "observed" | "ingested")}
          >
            <option value="observed">Clock: Observation Time (UTC)</option>
            <option value="ingested">Clock: Ingestion Time (UTC)</option>
          </select>
          <select
            className="ife-select"
            value={entryKind}
            onChange={(e) => setEntryKind(e.target.value)}
          >
            <option value="">All Activity</option>
            <option value="OBSERVATION">Observations</option>
            <option value="EVENT">Events</option>
            <option value="CLAIM_UPDATE">Claim Updates</option>
            <option value="VERIFICATION_CHANGE">Contradictions / Withdrawals</option>
            <option value="HUMAN_REVIEW">Human Reviews</option>
          </select>
        </div>

        <table className="ife-table">
          <tbody>
            {entries.slice(0, 12).map((item) => (
              <tr
                key={item.id}
                className="clickable"
                onClick={() => {
                  if (item.entity_id) onSelectEntity(item.entity_id);
                }}
              >
                <td className="ife-mono ife-muted" style={{ width: "135px" }}>
                  {item.primary_time.slice(0, 16).replace("T", " ")}Z
                </td>
                <td className="ife-mono" style={{ width: "135px" }}>
                  {item.entry_kind}
                </td>
                <td>{item.title}</td>
                <td style={{ width: "120px" }}>
                  {item.verification_status && <StatusBadge status={item.verification_status} />}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    );
  }

  return (
    <div className="ife-page" id="ife-timeline-page">
      <div className="ife-page-header">
        <div>
          <h2 className="ife-page-title">Chronological Intelligence Timeline</h2>
          <p className="ife-page-subtitle">
            Explicitly distinguishes real-world observation time from platform ingestion time across
            telemetry, events, claim evaluations, and analyst reviews.
          </p>
        </div>
        <div className="ife-toolbar">
          <select
            id="timeline-clock-mode"
            className="ife-select"
            value={sortBy}
            onChange={(e) => setSortBy(e.target.value as "observed" | "ingested")}
          >
            <option value="observed">Order by Observation Time (observed_at)</option>
            <option value="ingested">Order by Ingestion Time (ingested_at)</option>
          </select>

          <select
            id="timeline-kind-filter"
            className="ife-select"
            value={entryKind}
            onChange={(e) => setEntryKind(e.target.value)}
          >
            <option value="">All Entry Types</option>
            <option value="OBSERVATION">OBSERVATION</option>
            <option value="EVENT">EVENT</option>
            <option value="CLAIM_UPDATE">CLAIM_UPDATE</option>
            <option value="VERIFICATION_CHANGE">VERIFICATION_CHANGE</option>
            <option value="HUMAN_REVIEW">HUMAN_REVIEW</option>
          </select>

          <label className="ife-mono ife-secondary">
            <input
              type="checkbox"
              checked={scopeToSelected}
              disabled={!selectedEntityId}
              onChange={(e) => setScopeToSelected(e.target.checked)}
            />{" "}
            Selected Entity Only ({selectedEntityId || "none"})
          </label>
        </div>
      </div>

      <div className="ife-panel">
        <div className="ife-table-wrap">
          <table className="ife-table">
            <thead>
              <tr>
                <th>Observation Time (UTC)</th>
                <th>Ingestion Time (UTC)</th>
                <th>Delta</th>
                <th>Category</th>
                <th>Entry &amp; Supporting Context</th>
                <th>Entity</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              {entries.map((item) => {
                const lag = computeLagMinutes(item.observed_at, item.ingested_at);
                return (
                  <tr
                    key={item.id}
                    className={`clickable ${
                      item.entity_id && item.entity_id === selectedEntityId ? "selected" : ""
                    }`}
                    onClick={() => {
                      if (item.entity_id) onSelectEntity(item.entity_id);
                    }}
                  >
                    <td className="ife-mono">
                      {item.observed_at
                        ? `${item.observed_at.slice(0, 16).replace("T", " ")}Z`
                        : "—"}
                    </td>
                    <td className="ife-mono ife-muted">
                      {item.ingested_at
                        ? `${item.ingested_at.slice(0, 16).replace("T", " ")}Z`
                        : "—"}
                    </td>
                    <td className="ife-mono ife-muted">{lag || "—"}</td>
                    <td className="ife-mono">{item.entry_kind}</td>
                    <td>
                      <div>
                        <strong>{item.title}</strong>
                      </div>
                      <div className="ife-secondary" style={{ fontSize: "11.5px" }}>
                        {item.summary}
                      </div>
                    </td>
                    <td className="ife-mono">{item.entity_name || item.entity_id || "—"}</td>
                    <td>
                      {item.verification_status ? (
                        <StatusBadge status={item.verification_status} />
                      ) : (
                        <span className="ife-muted">—</span>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
