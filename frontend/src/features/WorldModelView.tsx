import React, { useState } from "react";
import { StatusBadge } from "../components/StatusBadge";
import { apiClient } from "../services/apiClient";
import type {
  AmbiguousMatchRecord,
  EntitySummary,
  SourceRecord,
  WorkspaceSection,
} from "../types/api";

interface WorldModelViewProps {
  entities: EntitySummary[];
  sources: SourceRecord[];
  ambiguousMatches: AmbiguousMatchRecord[];
  selectedEntityId: string | null;
  onSelectEntity: (entityId: string, navigateTo?: WorkspaceSection) => void;
  onDataMutated: () => void;
}

export const WorldModelView: React.FC<WorldModelViewProps> = ({
  entities,
  sources,
  ambiguousMatches,
  selectedEntityId,
  onSelectEntity,
  onDataMutated,
}) => {
  const [typeFilter, setTypeFilter] = useState<string>("");
  const [statusFilter, setStatusFilter] = useState<string>("");
  const [textFilter, setTextFilter] = useState<string>("");

  // Manual observation registration state
  const [obsEntityId, setObsEntityId] = useState<string>("ENT-BRG-001");
  const [obsSourceName, setObsSourceName] = useState<string>(
    "Duty Analyst Field Check (Synthetic)"
  );
  const [obsParentSource, setObsParentSource] = useState<string>("");
  const [obsProperty, setObsProperty] = useState<string>("operational_status");
  const [obsValue, setObsValue] = useState<string>("CLOSED");
  const [obsUnit, setObsUnit] = useState<string>("");
  const [obsAt, setObsAt] = useState<string>("2026-11-14T11:58:00Z");
  const [obsNotes, setObsNotes] = useState<string>("");
  const [obsStatusMsg, setObsStatusMsg] = useState<string | null>(null);

  // Ambiguous match resolution state
  const [resolveActor, setResolveActor] = useState<string>("analyst.peeters");
  const [resolveReason, setResolveReason] = useState<string>(
    "Verified coordinates against municipal bridge gazetteer."
  );

  const visibleEntities = entities.filter((ent) => {
    if (typeFilter && ent.entity_type !== typeFilter) return false;
    if (statusFilter && ent.primary_verification_status !== statusFilter) return false;
    if (textFilter.trim()) {
      const q = textFilter.trim().toLowerCase();
      if (
        !ent.name.toLowerCase().includes(q) &&
        !ent.id.toLowerCase().includes(q) &&
        !ent.description.toLowerCase().includes(q)
      ) {
        return false;
      }
    }
    return true;
  });

  const handleManualSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setObsStatusMsg(null);
    try {
      const res = await apiClient.createManualObservation({
        entity_id: obsEntityId,
        source_name: obsSourceName,
        source_type: "MANUAL_ENTRY",
        observed_at: obsAt,
        observed_property: obsProperty,
        observed_value: obsValue,
        measurement_unit: obsUnit || null,
        parent_source_id: obsParentSource || null,
        quality_notes: obsNotes || null,
        create_claim: true,
      });
      setObsStatusMsg(
        `Recorded observation ${res.observation_id}${
          res.claim_id ? ` and evaluated claim ${res.claim_id}` : ""
        }.`
      );
      onDataMutated();
      onSelectEntity(obsEntityId);
    } catch (err) {
      setObsStatusMsg(`Error: ${err instanceof Error ? err.message : String(err)}`);
    }
  };

  const handleResolveAmbiguous = async (
    matchId: string,
    action: "RESOLVE_AMBIGUOUS_MATCH" | "DISMISS_AMBIGUOUS_MATCH",
    targetEntityId: string | null
  ) => {
    try {
      await apiClient.resolveAmbiguousMatch(matchId, {
        action,
        resolved_entity_id: targetEntityId,
        actor: resolveActor,
        reason: resolveReason,
      });
      onDataMutated();
    } catch (err) {
      alert(err instanceof Error ? err.message : String(err));
    }
  };

  return (
    <div className="ife-page" id="ife-world-model-page">
      <div className="ife-page-header">
        <div>
          <h2 className="ife-page-title">Dynamic World Model Explorer</h2>
          <p className="ife-page-subtitle">
            Distinguishes persistent real-world infrastructure and hydrological entities from
            time-bounded claims and source observations.
          </p>
        </div>
        <div className="ife-toolbar">
          <input
            className="ife-input"
            placeholder="Filter by name or ID…"
            value={textFilter}
            onChange={(e) => setTextFilter(e.target.value)}
          />
          <select
            className="ife-select"
            value={typeFilter}
            onChange={(e) => setTypeFilter(e.target.value)}
          >
            <option value="">All Entity Types</option>
            <option value="BRIDGE">BRIDGE</option>
            <option value="ROAD">ROAD</option>
            <option value="RIVER">RIVER</option>
            <option value="WATER_SENSOR">WATER_SENSOR</option>
            <option value="WEATHER_STATION">WEATHER_STATION</option>
            <option value="FLOOD_ZONE">FLOOD_ZONE</option>
            <option value="FACILITY">FACILITY</option>
          </select>
          <select
            className="ife-select"
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
          >
            <option value="">All Verification States</option>
            <option value="CONTRADICTED">CONTRADICTED</option>
            <option value="UNCERTAIN">UNCERTAIN</option>
            <option value="UNREVIEWED">UNREVIEWED</option>
            <option value="SUPPORTED">SUPPORTED</option>
          </select>
        </div>
      </div>

      <section className="ife-panel">
        <div className="ife-panel-header">
          <h3 className="ife-panel-title">
            Registered Entities ({visibleEntities.length} / {entities.length})
          </h3>
        </div>
        <div className="ife-table-wrap">
          <table className="ife-table">
            <thead>
              <tr>
                <th>ID</th>
                <th>Name</th>
                <th>Type</th>
                <th>Geometry</th>
                <th>Obs / Claims</th>
                <th>Primary Status</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {visibleEntities.map((ent) => (
                <tr
                  key={ent.id}
                  className={`clickable ${ent.id === selectedEntityId ? "selected" : ""}`}
                  onClick={() => onSelectEntity(ent.id)}
                >
                  <td className="ife-mono">{ent.id}</td>
                  <td>
                    <strong>{ent.name}</strong>
                    <div className="ife-muted" style={{ fontSize: "11px" }}>
                      {ent.description}
                    </div>
                  </td>
                  <td className="ife-mono">{ent.entity_type}</td>
                  <td className="ife-mono ife-muted">
                    {ent.geometry_geojson?.type || "None"}
                    {ent.centroid_lat !== null && ent.centroid_lon !== null
                      ? ` (${ent.centroid_lat.toFixed(4)}, ${ent.centroid_lon.toFixed(4)})`
                      : ""}
                  </td>
                  <td className="ife-mono">
                    {ent.observation_count} / {ent.claim_count}
                  </td>
                  <td>
                    <StatusBadge status={ent.primary_verification_status} />
                  </td>
                  <td>
                    <button
                      type="button"
                      className="ife-btn sm"
                      onClick={(ev) => {
                        ev.stopPropagation();
                        onSelectEntity(ent.id, "globe");
                      }}
                    >
                      Globe
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <div className="ife-grid-2">
        <section className="ife-panel">
          <div className="ife-panel-header">
            <h3 className="ife-panel-title">Register Manual Observation (Layer A → D)</h3>
          </div>
          <form
            onSubmit={handleManualSubmit}
            style={{ display: "flex", flexDirection: "column", gap: "8px" }}
          >
            <div className="ife-toolbar">
              <select
                className="ife-select"
                style={{ flex: 1 }}
                value={obsEntityId}
                onChange={(e) => setObsEntityId(e.target.value)}
              >
                {entities.map((ent) => (
                  <option key={ent.id} value={ent.id}>
                    {ent.id} — {ent.name}
                  </option>
                ))}
              </select>
              <input
                className="ife-input"
                style={{ flex: 1 }}
                value={obsAt}
                onChange={(e) => setObsAt(e.target.value)}
                placeholder="ISO-8601 UTC timestamp"
                required
              />
            </div>

            <div className="ife-toolbar">
              <input
                className="ife-input"
                style={{ flex: 1 }}
                value={obsSourceName}
                onChange={(e) => setObsSourceName(e.target.value)}
                placeholder="Source name"
                required
              />
              <select
                className="ife-select"
                style={{ flex: 1 }}
                value={obsParentSource}
                onChange={(e) => setObsParentSource(e.target.value)}
              >
                <option value="">Independent Source (No Parent)</option>
                {sources.map((s) => (
                  <option key={s.id} value={s.id}>
                    Derived from {s.id} ({s.name.slice(0, 28)}…)
                  </option>
                ))}
              </select>
            </div>

            <div className="ife-toolbar">
              <input
                className="ife-input"
                style={{ flex: 1 }}
                value={obsProperty}
                onChange={(e) => setObsProperty(e.target.value)}
                placeholder="Property (e.g. water_level_cm, operational_status)"
                required
              />
              <input
                className="ife-input"
                style={{ width: "130px" }}
                value={obsValue}
                onChange={(e) => setObsValue(e.target.value)}
                placeholder="Value or UNKNOWN"
                required
              />
              <input
                className="ife-input"
                style={{ width: "80px" }}
                value={obsUnit}
                onChange={(e) => setObsUnit(e.target.value)}
                placeholder="Unit (cm, m)"
              />
            </div>

            <input
              className="ife-input"
              value={obsNotes}
              onChange={(e) => setObsNotes(e.target.value)}
              placeholder="Optional quality or field notes…"
            />

            <div>
              <button type="submit" className="ife-btn primary">
                Ingest, Normalise &amp; Verify Observation
              </button>
            </div>
            {obsStatusMsg && <div className="ife-mono ife-secondary">{obsStatusMsg}</div>}
          </form>
        </section>

        <section className="ife-panel">
          <div className="ife-panel-header">
            <h3 className="ife-panel-title">
              Ambiguous Entity Matches ({ambiguousMatches.length})
            </h3>
          </div>
          <p className="ife-muted" style={{ marginTop: 0, fontSize: "11.5px" }}>
            Ambiguous incoming references are never silently merged; human analysts explicitly link
            or dismiss candidates.
          </p>
          <div className="ife-toolbar" style={{ marginBottom: "8px" }}>
            <input
              className="ife-input"
              value={resolveActor}
              onChange={(e) => setResolveActor(e.target.value)}
              placeholder="Reviewer ID"
            />
            <input
              className="ife-input"
              style={{ flex: 1 }}
              value={resolveReason}
              onChange={(e) => setResolveReason(e.target.value)}
              placeholder="Resolution rationale"
            />
          </div>
          {ambiguousMatches.map((amb) => (
            <div
              key={amb.id}
              style={{
                background: "var(--bg-elevated)",
                border: "1px solid var(--border-hairline)",
                borderRadius: "4px",
                padding: "8px",
                marginBottom: "8px",
              }}
            >
              <div style={{ display: "flex", justifyContent: "space-between" }}>
                <strong>&ldquo;{amb.raw_entity_name}&rdquo;</strong>
                <span className="ife-badge uncertain">{amb.resolution_status}</span>
              </div>
              <div className="ife-secondary" style={{ fontSize: "11.5px", marginTop: "3px" }}>
                {amb.match_reason}
              </div>
              {amb.resolution_status === "PENDING_REVIEW" && (
                <div className="ife-toolbar" style={{ marginTop: "6px" }}>
                  {amb.candidate_entity_ids.map((cid, idx) => (
                    <button
                      key={cid}
                      type="button"
                      className="ife-btn primary sm"
                      onClick={() =>
                        handleResolveAmbiguous(amb.id, "RESOLVE_AMBIGUOUS_MATCH", cid)
                      }
                    >
                      Link → {amb.candidate_entity_names[idx] || cid}
                    </button>
                  ))}
                  <button
                    type="button"
                    className="ife-btn sm"
                    onClick={() =>
                      handleResolveAmbiguous(amb.id, "DISMISS_AMBIGUOUS_MATCH", null)
                    }
                  >
                    Dismiss
                  </button>
                </div>
              )}
            </div>
          ))}
        </section>
      </div>
    </div>
  );
};
