import React, { useState } from "react";
import { apiClient } from "../services/apiClient";
import type { ImportResult, SourceRecord } from "../types/api";

interface SourcesViewProps {
  sources: SourceRecord[];
  onDataMutated: () => void;
}

const SAMPLE_CSV_SNIPPET = `id,entity_ref,observed_at,observed_property,observed_value,unit,quality_notes
OBS-IMP-101,ENT-SEN-001,2026-11-14T11:59:00Z,water_level_cm,419,cm,Supplementary check reading`;

export const SourcesView: React.FC<SourcesViewProps> = ({ sources, onDataMutated }) => {
  const [formatName, setFormatName] = useState<"csv" | "json" | "geojson">("csv");
  const [sourceName, setSourceName] = useState<string>(
    "Supplementary Field Telemetry Batch (Synthetic)"
  );
  const [sourceType, setSourceType] = useState<string>("SYNTHETIC_DATASET");
  const [parentSourceId, setParentSourceId] = useState<string>("");
  const [rawContent, setRawContent] = useState<string>(SAMPLE_CSV_SNIPPET);
  const [importResult, setImportResult] = useState<ImportResult | null>(null);
  const [importErr, setImportErr] = useState<string | null>(null);

  const handleRawImport = async (e: React.FormEvent) => {
    e.preventDefault();
    setImportErr(null);
    try {
      const res = await apiClient.importRawDataset({
        format_name: formatName,
        content: rawContent,
        source_name: sourceName,
        source_type: sourceType,
        original_reference: `manual-import://${formatName}`,
        parent_source_id: parentSourceId || null,
      });
      setImportResult(res);
      onDataMutated();
    } catch (err) {
      setImportErr(err instanceof Error ? err.message : String(err));
    }
  };

  const handleFileUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setImportErr(null);
    const form = new FormData();
    form.append("file", file);
    form.append("source_name", `${file.name} (Uploaded)`);
    form.append("source_type", sourceType);
    if (parentSourceId) form.append("parent_source_id", parentSourceId);

    try {
      const res = await apiClient.importFileDataset(form);
      setImportResult(res);
      onDataMutated();
    } catch (err) {
      setImportErr(err instanceof Error ? err.message : String(err));
    }
  };

  return (
    <div className="ife-page" id="ife-sources-page">
      <div className="ife-page-header">
        <div>
          <h2 className="ife-page-title">Source Provenance, Lineage &amp; Dataset Acquisition</h2>
          <p className="ife-page-subtitle">
            Tracks original source references, derivation chains (parent → child), and SHA-256
            content integrity digests. Note: a SHA-256 digest verifies byte integrity relative to a
            recorded import, never factual truth.
          </p>
        </div>
      </div>

      <section className="ife-panel">
        <div className="ife-panel-header">
          <h3 className="ife-panel-title">Registered Sources ({sources.length})</h3>
        </div>
        <div className="ife-table-wrap">
          <table className="ife-table">
            <thead>
              <tr>
                <th>Source ID</th>
                <th>Name &amp; Notes</th>
                <th>Type</th>
                <th>Lineage / Independence</th>
                <th>Obs</th>
                <th>SHA-256 Content Integrity</th>
                <th>Ingested (UTC)</th>
              </tr>
            </thead>
            <tbody>
              {sources.map((src) => (
                <tr key={src.id}>
                  <td className="ife-mono">{src.id}</td>
                  <td>
                    <strong>{src.name}</strong>
                    {src.reliability_notes && (
                      <div className="ife-muted" style={{ fontSize: "11px" }}>
                        Reliability note: {src.reliability_notes}
                      </div>
                    )}
                  </td>
                  <td className="ife-mono">{src.source_type}</td>
                  <td>
                    {src.derivation_depth > 0 ? (
                      <div>
                        <span className="ife-badge uncertain">
                          DERIVED (depth {src.derivation_depth})
                        </span>
                        <div className="ife-mono ife-muted" style={{ marginTop: "3px" }}>
                          {src.derivation_chain.join(" → ")}
                        </div>
                      </div>
                    ) : (
                      <span className="ife-badge supported">INDEPENDENT ROOT</span>
                    )}
                  </td>
                  <td className="ife-mono">{src.observation_count}</td>
                  <td className="ife-mono ife-muted">
                    {src.content_hash ? `${src.content_hash.slice(0, 14)}…` : "manual"}
                  </td>
                  <td className="ife-mono ife-muted">
                    {src.ingested_at.slice(0, 16).replace("T", " ")}Z
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="ife-panel">
        <div className="ife-panel-header">
          <h3 className="ife-panel-title">
            Layer A Acquisition — Import CSV, JSON, or GeoJSON Dataset
          </h3>
        </div>
        <form
          onSubmit={handleRawImport}
          style={{ display: "flex", flexDirection: "column", gap: "10px" }}
        >
          <div className="ife-toolbar">
            <select
              className="ife-select"
              value={formatName}
              onChange={(e) => setFormatName(e.target.value as "csv" | "json" | "geojson")}
            >
              <option value="csv">CSV Observations</option>
              <option value="json">JSON Dataset</option>
              <option value="geojson">GeoJSON FeatureCollection</option>
            </select>

            <input
              className="ife-input"
              style={{ flex: 1 }}
              value={sourceName}
              onChange={(e) => setSourceName(e.target.value)}
              placeholder="Source display name"
              required
            />

            <select
              className="ife-select"
              value={sourceType}
              onChange={(e) => setSourceType(e.target.value)}
            >
              <option value="SYNTHETIC_DATASET">SYNTHETIC_DATASET</option>
              <option value="SENSOR_TELEMETRY">SENSOR_TELEMETRY</option>
              <option value="MUNICIPAL_REPORT">MUNICIPAL_REPORT</option>
              <option value="FIELD_INSPECTION">FIELD_INSPECTION</option>
              <option value="PUBLIC_REPORT">PUBLIC_REPORT</option>
              <option value="NEWS_BULLETIN">NEWS_BULLETIN</option>
            </select>

            <select
              className="ife-select"
              value={parentSourceId}
              onChange={(e) => setParentSourceId(e.target.value)}
            >
              <option value="">Independent Root Source</option>
              {sources.map((s) => (
                <option key={s.id} value={s.id}>
                  Derived from {s.id}
                </option>
              ))}
            </select>
          </div>

          <textarea
            className="ife-textarea ife-mono"
            rows={5}
            value={rawContent}
            onChange={(e) => setRawContent(e.target.value)}
          />

          <div className="ife-toolbar">
            <button type="submit" className="ife-btn primary">
              Validate &amp; Import Payload
            </button>
            <label className="ife-btn" style={{ cursor: "pointer" }}>
              Upload File (.csv / .json / .geojson)
              <input
                type="file"
                accept=".csv,.json,.geojson"
                style={{ display: "none" }}
                onChange={handleFileUpload}
              />
            </label>
          </div>
        </form>

        {importErr && (
          <div className="ife-brief-box alert" style={{ marginTop: "10px" }}>
            Import rejected: {importErr}
          </div>
        )}

        {importResult && (
          <div
            className={`ife-brief-box ${
              importResult.status === "REJECTED" || importResult.duplicate_detected ? "alert" : ""
            }`}
            style={{ marginTop: "10px" }}
          >
            <div>
              <strong>Status: {importResult.status}</strong> — {importResult.message}
            </div>
            <div className="ife-mono ife-muted" style={{ marginTop: "4px" }}>
              SHA-256: {importResult.content_hash}
            </div>
            {importResult.errors.length > 0 && (
              <ul style={{ margin: "6px 0 0", paddingLeft: "18px" }}>
                {importResult.errors.map((err, i) => (
                  <li key={`${err.row_or_item}-${i}`} className="ife-mono">
                    [{err.row_or_item}] {err.field ? `${err.field}: ` : ""}
                    {err.message}
                  </li>
                ))}
              </ul>
            )}
          </div>
        )}
      </section>
    </div>
  );
};
