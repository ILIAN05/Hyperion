import React, { useEffect, useState } from "react";
import { apiClient } from "../services/apiClient";
import type { HealthInfo, SearchResults, WorkspaceSection } from "../types/api";
import { StatusBadge } from "./StatusBadge";

interface TopBarProps {
  health: HealthInfo | null;
  contradictionCount: number;
  onSelectEntity: (entityId: string, navigateTo?: WorkspaceSection) => void;
  onNavigate: (section: WorkspaceSection) => void;
  onRefreshAll: () => void;
}

export const TopBar: React.FC<TopBarProps> = ({
  health,
  contradictionCount,
  onSelectEntity,
  onNavigate,
  onRefreshAll,
}) => {
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<SearchResults | null>(null);
  const [open, setOpen] = useState(false);

  useEffect(() => {
    const trimmed = query.trim();
    if (trimmed.length < 2) {
      setResults(null);
      return;
    }
    const handle = window.setTimeout(() => {
      apiClient
        .searchAll(trimmed)
        .then((res) => {
          setResults(res);
          setOpen(true);
        })
        .catch(() => setResults(null));
    }, 180);
    return () => window.clearTimeout(handle);
  }, [query]);

  const hasAnyResults =
    results &&
    (results.entities.length > 0 ||
      results.claims.length > 0 ||
      results.sources.length > 0 ||
      results.events.length > 0);

  return (
    <header className="ife-topbar" id="ife-topbar">
      <div className="ife-brand">
        <div className="ife-brand-mark" aria-hidden="true">
          SI
        </div>
        <div className="ife-brand-titles">
          <h1>SOVEREIGN INTELLIGENCE</h1>
          <span className="ife-brand-subtitle">
            Intelligence Fusion Engine — Prototype 001
          </span>
        </div>
        <span
          className="ife-synthetic-banner"
          id="ife-synthetic-indicator"
          title="All entities, telemetry readings, and municipal dispatches in this workstation are synthetic civilian demonstration records."
        >
          SYNTHETIC DATASET · NON-OPERATIONAL
        </span>
      </div>

      <div className="ife-search-wrap">
        <input
          id="ife-global-search-input"
          type="search"
          className="ife-search-input"
          placeholder="Search entities, bridges, sensors, claims, sources, events…"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          onFocus={() => {
            if (results) setOpen(true);
          }}
          aria-label="Global intelligence search"
        />
        {open && query.trim().length >= 2 && (
          <div className="ife-search-dropdown" role="listbox">
            {!results || !hasAnyResults ? (
              <div className="ife-muted" style={{ padding: "8px" }}>
                No matching records for &ldquo;{query.trim()}&rdquo;.
              </div>
            ) : (
              <>
                {results.entities.length > 0 && (
                  <div>
                    <div className="ife-search-group-label">Entities</div>
                    {results.entities.slice(0, 6).map((ent) => (
                      <button
                        key={ent.id}
                        type="button"
                        className="ife-search-item"
                        onClick={() => {
                          onSelectEntity(ent.id);
                          setOpen(false);
                        }}
                      >
                        <span>
                          <strong>{ent.name}</strong>{" "}
                          <span className="ife-mono ife-muted">[{ent.id}]</span>
                        </span>
                        <StatusBadge status={ent.primary_verification_status} />
                      </button>
                    ))}
                  </div>
                )}

                {results.claims.length > 0 && (
                  <div>
                    <div className="ife-search-group-label">Claims</div>
                    {results.claims.slice(0, 5).map((clm) => (
                      <button
                        key={clm.id}
                        type="button"
                        className="ife-search-item"
                        onClick={() => {
                          onSelectEntity(clm.subject_entity_id, "verification");
                          setOpen(false);
                        }}
                      >
                        <span>
                          {clm.subject_entity_name || clm.subject_entity_id} ·{" "}
                          <span className="ife-mono">
                            {clm.predicate}={clm.object_value}
                          </span>
                        </span>
                        <StatusBadge status={clm.verification_status} stale={clm.is_stale} />
                      </button>
                    ))}
                  </div>
                )}

                {results.sources.length > 0 && (
                  <div>
                    <div className="ife-search-group-label">Sources</div>
                    {results.sources.slice(0, 4).map((src) => (
                      <button
                        key={src.id}
                        type="button"
                        className="ife-search-item"
                        onClick={() => {
                          onNavigate("sources");
                          setOpen(false);
                        }}
                      >
                        <span>{src.name}</span>
                        <span className="ife-mono ife-muted">{src.id}</span>
                      </button>
                    ))}
                  </div>
                )}
              </>
            )}
            <div style={{ textAlign: "right", paddingTop: "4px" }}>
              <button
                type="button"
                className="ife-btn sm"
                onClick={() => setOpen(false)}
              >
                Close
              </button>
            </div>
          </div>
        )}
      </div>

      <div className="ife-topbar-status">
        {contradictionCount > 0 && (
          <button
            id="ife-topbar-contradictions-btn"
            type="button"
            className="ife-btn danger sm"
            onClick={() => onNavigate("verification")}
            title="Open unresolved contradictions in Evidence & Verification workspace"
          >
            {contradictionCount} CONTRADICTED
          </button>
        )}
        <span title="Backend persistence and evaluation reference clock">
          <span className={`ife-status-dot ${health ? "" : "offline"}`} />{" "}
          {health
            ? `${health.database_dialect.toUpperCase()} · v${health.version} · REF ${health.reference_time_utc.slice(0, 16).replace("T", " ")}Z`
            : "API DISCONNECTED"}
        </span>
        <button
          id="ife-refresh-btn"
          type="button"
          className="ife-btn sm"
          onClick={onRefreshAll}
          title="Reload live backend state"
        >
          Sync
        </button>
      </div>
    </header>
  );
};
