import React, { useState } from "react";
import { apiClient } from "../services/apiClient";
import type { HealthInfo } from "../types/api";

interface SettingsViewProps {
  health: HealthInfo | null;
  onDataMutated: () => void;
}

export const SettingsView: React.FC<SettingsViewProps> = ({ health, onDataMutated }) => {
  const [resetMessage, setResetMessage] = useState<string | null>(null);
  const [busy, setBusy] = useState<boolean>(false);

  const handleDeterministicReset = async () => {
    setBusy(true);
    setResetMessage(null);
    try {
      const res = await apiClient.resetSyntheticDemo();
      setResetMessage(
        `Deterministic database reset complete: ${JSON.stringify(res)}. All synthetic records restored to baseline.`
      );
      onDataMutated();
    } catch (err) {
      setResetMessage(`Reset failed: ${err instanceof Error ? err.message : String(err)}`);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="ife-page" id="ife-settings-page">
      <div className="ife-page-header">
        <div>
          <h2 className="ife-page-title">System Configuration, Reproducibility &amp; Boundaries</h2>
          <p className="ife-page-subtitle">
            Local-first configuration readouts, deterministic demonstration reset, and documented
            prototype boundaries.
          </p>
        </div>
      </div>

      <div className="ife-grid-2">
        <section className="ife-panel">
          <div className="ife-panel-header">
            <h3 className="ife-panel-title">Active Runtime Parameters</h3>
          </div>
          <table className="ife-table">
            <tbody>
              <tr>
                <td className="ife-muted">Application</td>
                <td className="ife-mono">{health?.app_name || "SOVEREIGN INTELLIGENCE"}</td>
              </tr>
              <tr>
                <td className="ife-muted">Version</td>
                <td className="ife-mono">{health?.version || "0.0.1"}</td>
              </tr>
              <tr>
                <td className="ife-muted">Persistence Dialect</td>
                <td className="ife-mono">
                  {health?.database_dialect || "sqlite"} (PostgreSQL/PostGIS portable schema)
                </td>
              </tr>
              <tr>
                <td className="ife-muted">Synthetic Mode</td>
                <td className="ife-mono">{health?.synthetic_mode ? "ENABLED" : "DISABLED"}</td>
              </tr>
              <tr>
                <td className="ife-muted">Evaluation Reference Clock</td>
                <td className="ife-mono">{health?.reference_time_utc || "—"}</td>
              </tr>
              <tr>
                <td className="ife-muted">Default Freshness Window</td>
                <td className="ife-mono">{health?.freshness_threshold_hours ?? 6} hours</td>
              </tr>
              <tr>
                <td className="ife-muted">Geospatial Mode</td>
                <td className="ife-mono">CesiumJS Ion-Free (OpenStreetMap + Offline Grid)</td>
              </tr>
            </tbody>
          </table>
        </section>

        <section className="ife-panel">
          <div className="ife-panel-header">
            <h3 className="ife-panel-title">Deterministic Demonstration Reset</h3>
          </div>
          <p className="ife-secondary">
            Drops current runtime SQLite tables and deterministically reloads the canonical{" "}
            <em>Valderen-aan-de-Demer</em> synthetic flood dataset, reproducing identical entity,
            observation, lineage, and verification states (Acceptance Test 009).
          </p>
          <button
            id="ife-reset-demo-btn"
            type="button"
            className="ife-btn danger"
            disabled={busy}
            onClick={handleDeterministicReset}
          >
            {busy ? "Resetting Database…" : "Reset & Re-Seed Synthetic Database"}
          </button>
          {resetMessage && (
            <div className="ife-brief-box" style={{ marginTop: "10px" }}>
              {resetMessage}
            </div>
          )}
        </section>
      </div>

      <section className="ife-panel">
        <div className="ife-panel-header">
          <h3 className="ife-panel-title">
            Documented Prototype 001 Scope &amp; Security Boundaries
          </h3>
        </div>
        <ul className="ife-secondary" style={{ margin: 0, paddingLeft: "18px", lineHeight: 1.65 }}>
          <li>
            <strong>Local-First Proof of Concept:</strong> Bound to <code>127.0.0.1</code> by
            default with restrictive CORS and 5 MiB upload caps; does not claim production
            multi-tenant security.
          </li>
          <li>
            <strong>Authentication &amp; RBAC (Future Requirement):</strong> Multi-analyst
            deployment requires OIDC/mTLS authentication, role-based review permissions, encrypted
            PostgreSQL/PostGIS storage, and tamper-evident cryptographic audit signing.
          </li>
          <li>
            <strong>Future EO &amp; AI Interfaces Prepared:</strong> Protocol boundaries for
            Copernicus Data Space Ecosystem, STAC 1.0 scene discovery, Cloud Optimized GeoTIFF
            sampling, and local evidence-linked AI synthesis are defined in{" "}
            <code>backend/app/geospatial/interfaces.py</code> and{" "}
            <code>backend/app/analysis/interfaces.py</code>.
          </li>
        </ul>
      </section>
    </div>
  );
};
