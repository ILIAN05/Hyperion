import React, { useEffect, useState } from "react";
import { StatusBadge } from "../components/StatusBadge";
import { apiClient } from "../services/apiClient";
import type {
  ClaimRecord,
  VerificationStatus,
  VerificationSummary,
  WorkspaceSection,
} from "../types/api";

interface VerificationViewProps {
  verification: VerificationSummary | null;
  allClaims: ClaimRecord[];
  selectedEntityId: string | null;
  onSelectEntity: (entityId: string, navigateTo?: WorkspaceSection) => void;
  onDataMutated: () => void;
}

export const VerificationView: React.FC<VerificationViewProps> = ({
  verification,
  allClaims,
  selectedEntityId,
  onSelectEntity,
  onDataMutated,
}) => {
  const [filterBucket, setFilterBucket] = useState<
    "ATTENTION" | "CONTRADICTED" | "UNCERTAIN" | "ALL"
  >("ATTENTION");
  const [activeClaimId, setActiveClaimId] = useState<string | null>(null);

  // Human review form state
  const [actor, setActor] = useState<string>("analyst.dubois (Senior Verification Officer)");
  const [newStatus, setNewStatus] = useState<VerificationStatus>("SUPPORTED");
  const [reason, setReason] = useState<string>("");
  const [feedback, setFeedback] = useState<string | null>(null);

  const displayedClaims = allClaims.filter((c) => {
    if (filterBucket === "CONTRADICTED") return c.verification_status === "CONTRADICTED";
    if (filterBucket === "UNCERTAIN")
      return c.verification_status === "UNCERTAIN" || c.verification_status === "UNREVIEWED";
    if (filterBucket === "ATTENTION") {
      return (
        c.verification_status === "CONTRADICTED" ||
        c.verification_status === "UNCERTAIN" ||
        c.verification_status === "UNREVIEWED"
      );
    }
    return true;
  });

  useEffect(() => {
    if (selectedEntityId) {
      const entityMatch = displayedClaims.find((c) => c.subject_entity_id === selectedEntityId);
      if (entityMatch) {
        setActiveClaimId(entityMatch.id);
        return;
      }
    }
    if (!activeClaimId && displayedClaims.length > 0) {
      setActiveClaimId(displayedClaims[0].id);
    }
  }, [selectedEntityId, displayedClaims, activeClaimId]);

  const activeClaim =
    allClaims.find((c) => c.id === activeClaimId) || displayedClaims[0] || null;

  const handleReviewSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeClaim) return;
    setFeedback(null);
    try {
      await apiClient.submitClaimReview({
        claim_id: activeClaim.id,
        new_status: newStatus,
        actor,
        reason,
      });
      setReason("");
      setFeedback(`Recorded immutable human review for ${activeClaim.id} -> ${newStatus}.`);
      onDataMutated();
    } catch (err) {
      setFeedback(`Review error: ${err instanceof Error ? err.message : String(err)}`);
    }
  };

  return (
    <div className="ife-page" id="ife-verification-page">
      <div className="ife-page-header">
        <div>
          <h2 className="ife-page-title">Evidence &amp; Verification Workspace (Layer D)</h2>
          <p className="ife-page-subtitle">
            Deterministic rule-based evaluation of source independence, temporal validity overlap,
            and freshness. The system never silently decides which conflicting source is truthful.
          </p>
        </div>
        <div className="ife-toolbar">
          {(["ATTENTION", "CONTRADICTED", "UNCERTAIN", "ALL"] as const).map((bucket) => (
            <button
              key={bucket}
              type="button"
              className={`ife-btn sm ${filterBucket === bucket ? "primary" : ""}`}
              onClick={() => setFilterBucket(bucket)}
            >
              {bucket === "ATTENTION" ? "Needs Attention" : bucket}
            </button>
          ))}
        </div>
      </div>

      <div style={{ display: "grid", gridTemplateColumns: "340px 1fr", gap: "14px" }}>
        <section className="ife-panel" style={{ maxHeight: "680px", overflowY: "auto" }}>
          <div className="ife-panel-header">
            <h3 className="ife-panel-title">Claims Queue ({displayedClaims.length})</h3>
          </div>
          <div style={{ display: "flex", flexDirection: "column", gap: "6px" }}>
            {displayedClaims.map((clm) => (
              <div
                key={clm.id}
                style={{
                  padding: "8px",
                  borderRadius: "4px",
                  border:
                    activeClaim?.id === clm.id
                      ? "1px solid var(--border-focus)"
                      : "1px solid var(--border-hairline)",
                  background:
                    activeClaim?.id === clm.id ? "var(--bg-active)" : "var(--bg-elevated)",
                  cursor: "pointer",
                }}
                onClick={() => {
                  setActiveClaimId(clm.id);
                  onSelectEntity(clm.subject_entity_id);
                }}
              >
                <div style={{ display: "flex", justifyContent: "space-between", gap: "6px" }}>
                  <strong style={{ fontSize: "12px" }}>
                    {clm.subject_entity_name || clm.subject_entity_id}
                  </strong>
                  <StatusBadge status={clm.verification_status} stale={clm.is_stale} />
                </div>
                <div className="ife-mono" style={{ marginTop: "3px" }}>
                  {clm.predicate} = {clm.object_value}
                  {clm.unit ? ` ${clm.unit}` : ""}
                </div>
                <div className="ife-mono ife-muted" style={{ marginTop: "2px" }}>
                  {clm.id} · {clm.supporting_evidence.length} sup /{" "}
                  {clm.contradicting_evidence.length} contra
                </div>
              </div>
            ))}
          </div>
        </section>

        <section className="ife-panel">
          {!activeClaim ? (
            <div className="ife-muted">Select a claim from the queue to inspect provenance.</div>
          ) : (
            <div style={{ display: "flex", flexDirection: "column", gap: "14px" }}>
              <div
                style={{
                  display: "flex",
                  justifyContent: "space-between",
                  alignItems: "flex-start",
                  borderBottom: "1px solid var(--border-hairline)",
                  paddingBottom: "10px",
                }}
              >
                <div>
                  <div className="ife-mono ife-muted">
                    {activeClaim.id} · Version {activeClaim.version} · Origin:{" "}
                    {activeClaim.origin_type}
                  </div>
                  <h3 style={{ margin: "4px 0" }}>
                    {activeClaim.subject_entity_name || activeClaim.subject_entity_id} —{" "}
                    <span className="ife-mono">
                      {activeClaim.predicate} = {activeClaim.object_value}
                      {activeClaim.unit ? ` ${activeClaim.unit}` : ""}
                    </span>
                  </h3>
                  <div className="ife-mono ife-muted">
                    Validity Period:{" "}
                    {activeClaim.valid_from
                      ? `${activeClaim.valid_from.slice(0, 16).replace("T", " ")}Z`
                      : "unbounded"}{" "}
                    →{" "}
                    {activeClaim.valid_to
                      ? `${activeClaim.valid_to.slice(0, 16).replace("T", " ")}Z`
                      : "open-ended"}
                  </div>
                </div>
                <div style={{ display: "flex", gap: "8px", alignItems: "center" }}>
                  <StatusBadge
                    status={activeClaim.verification_status}
                    stale={activeClaim.is_stale}
                  />
                  <button
                    type="button"
                    className="ife-btn sm"
                    onClick={() => onSelectEntity(activeClaim.subject_entity_id, "globe")}
                  >
                    Fly to Globe
                  </button>
                </div>
              </div>

              <div
                className={`ife-brief-box ${
                  activeClaim.verification_status === "CONTRADICTED" ? "alert" : ""
                }`}
              >
                <strong>Verification Explanation:</strong> {activeClaim.explanation}
              </div>

              <div className="ife-grid-2">
                <div>
                  <div className="ife-panel-title" style={{ marginBottom: "6px" }}>
                    Supporting Evidence ({activeClaim.supporting_evidence.length} obs ·{" "}
                    {activeClaim.independent_support_count} independent root source(s))
                  </div>
                  {activeClaim.supporting_evidence.length === 0 ? (
                    <div className="ife-muted">
                      No supporting observations linked (unsupported / hypothetical assertion).
                    </div>
                  ) : (
                    activeClaim.supporting_evidence.map((ev) => (
                      <div
                        key={`${ev.observation_id}-sup`}
                        style={{
                          background: "var(--bg-elevated)",
                          border: "1px solid var(--teal-border)",
                          borderRadius: "4px",
                          padding: "8px",
                          marginBottom: "6px",
                        }}
                      >
                        <div style={{ display: "flex", justifyContent: "space-between" }}>
                          <strong>{ev.source_name}</strong>
                          {ev.is_derived_source ? (
                            <span className="ife-badge uncertain">
                              DERIVED → {ev.root_source_id}
                            </span>
                          ) : (
                            <span className="ife-badge supported">ROOT: {ev.root_source_id}</span>
                          )}
                        </div>
                        <div className="ife-mono" style={{ marginTop: "3px" }}>
                          {ev.observation_id}: {ev.observed_property} = {ev.observed_value}
                          {ev.measurement_unit ? ` ${ev.measurement_unit}` : ""}
                        </div>
                        <div className="ife-mono ife-muted">
                          Observed: {ev.observed_at.slice(0, 16).replace("T", " ")}Z · Ingested:{" "}
                          {ev.ingested_at.slice(0, 16).replace("T", " ")}Z
                        </div>
                      </div>
                    ))
                  )}
                </div>

                <div>
                  <div className="ife-panel-title" style={{ marginBottom: "6px" }}>
                    Contradicting Evidence ({activeClaim.contradicting_evidence.length} obs ·{" "}
                    {activeClaim.independent_contradict_count} independent root source(s))
                  </div>
                  {activeClaim.contradicting_evidence.length === 0 ? (
                    <div className="ife-muted">
                      No overlapping incompatible observations detected.
                    </div>
                  ) : (
                    activeClaim.contradicting_evidence.map((ev) => (
                      <div
                        key={`${ev.observation_id}-con`}
                        style={{
                          background: "var(--bg-elevated)",
                          border: "1px solid var(--red-border)",
                          borderRadius: "4px",
                          padding: "8px",
                          marginBottom: "6px",
                        }}
                      >
                        <div style={{ display: "flex", justifyContent: "space-between" }}>
                          <strong>{ev.source_name}</strong>
                          <span className="ife-badge contradicted">ROOT: {ev.root_source_id}</span>
                        </div>
                        <div className="ife-mono" style={{ marginTop: "3px" }}>
                          {ev.observation_id}: {ev.observed_property} = {ev.observed_value}
                          {ev.measurement_unit ? ` ${ev.measurement_unit}` : ""}
                        </div>
                        <div className="ife-mono ife-muted">
                          Observed: {ev.observed_at.slice(0, 16).replace("T", " ")}Z
                        </div>
                      </div>
                    ))
                  )}
                </div>
              </div>

              <div
                style={{
                  borderTop: "1px solid var(--border-hairline)",
                  paddingTop: "10px",
                }}
              >
                <div className="ife-panel-title" style={{ marginBottom: "8px" }}>
                  Human Review &amp; Adjudication Controls
                </div>
                <form
                  onSubmit={handleReviewSubmit}
                  style={{ display: "flex", flexDirection: "column", gap: "8px" }}
                >
                  <div className="ife-toolbar">
                    <input
                      id="review-actor-input"
                      className="ife-input"
                      style={{ flex: 1 }}
                      value={actor}
                      onChange={(e) => setActor(e.target.value)}
                      placeholder="Reviewer identifier / role"
                      required
                    />
                    <select
                      id="review-status-select"
                      className="ife-select"
                      value={newStatus}
                      onChange={(e) => setNewStatus(e.target.value as VerificationStatus)}
                    >
                      <option value="SUPPORTED">Assign SUPPORTED</option>
                      <option value="CONTRADICTED">Keep CONTRADICTED</option>
                      <option value="UNCERTAIN">Mark UNCERTAIN</option>
                      <option value="WITHDRAWN">Mark WITHDRAWN</option>
                      <option value="UNREVIEWED">Reopen UNREVIEWED</option>
                    </select>
                  </div>
                  <textarea
                    id="review-reason-textarea"
                    className="ife-textarea"
                    rows={2}
                    value={reason}
                    onChange={(e) => setReason(e.target.value)}
                    placeholder="Document evidentiary rationale for this verification status decision (min 5 chars)…"
                    required
                    minLength={5}
                  />
                  <div>
                    <button id="review-submit-btn" type="submit" className="ife-btn primary">
                      Record Human Review Decision
                    </button>
                  </div>
                  {feedback && <div className="ife-mono ife-secondary">{feedback}</div>}
                </form>
              </div>

              <div>
                <div className="ife-panel-title" style={{ marginBottom: "6px" }}>
                  Claim Review Audit History ({activeClaim.review_history.length})
                </div>
                {activeClaim.review_history.length === 0 ? (
                  <div className="ife-muted">
                    No manual human review decisions recorded yet for this claim.
                  </div>
                ) : (
                  activeClaim.review_history.map((rev) => (
                    <div
                      key={rev.id}
                      style={{
                        borderLeft: "2px solid var(--border-strong)",
                        paddingLeft: "10px",
                        marginBottom: "8px",
                      }}
                    >
                      <div className="ife-mono">
                        <strong>{rev.actor}</strong> · {rev.action} ·{" "}
                        {rev.timestamp.slice(0, 19).replace("T", " ")}Z
                      </div>
                      <div className="ife-mono ife-muted">
                        Previous:{" "}
                        {String(rev.previous_state_json.verification_status || "unknown")} → New:{" "}
                        {String(rev.new_state_json.verification_status || "unknown")}
                      </div>
                      <div className="ife-secondary" style={{ fontSize: "11.5px" }}>
                        {rev.reason}
                      </div>
                    </div>
                  ))
                )}
              </div>
            </div>
          )}
        </section>
      </div>

      {verification && verification.recent_reviews.length > 0 && (
        <section className="ife-panel">
          <div className="ife-panel-header">
            <h3 className="ife-panel-title">Global Immutable Review &amp; Audit Log</h3>
          </div>
          <table className="ife-table">
            <thead>
              <tr>
                <th>Audit ID</th>
                <th>Timestamp (UTC)</th>
                <th>Target</th>
                <th>Actor</th>
                <th>State Transition</th>
                <th>Rationale</th>
              </tr>
            </thead>
            <tbody>
              {verification.recent_reviews.map((rev) => (
                <tr key={rev.id}>
                  <td className="ife-mono">{rev.id}</td>
                  <td className="ife-mono ife-muted">
                    {rev.timestamp.slice(0, 19).replace("T", " ")}Z
                  </td>
                  <td className="ife-mono">
                    {rev.target_record_type}:{rev.target_record_id}
                  </td>
                  <td className="ife-mono">{rev.actor}</td>
                  <td className="ife-mono">
                    {String(
                      rev.previous_state_json.verification_status ||
                        rev.previous_state_json.resolution_status ||
                        "—"
                    )}{" "}
                    →{" "}
                    {String(
                      rev.new_state_json.verification_status ||
                        rev.new_state_json.resolution_status ||
                        "—"
                    )}
                  </td>
                  <td>{rev.reason}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      )}
    </div>
  );
};
