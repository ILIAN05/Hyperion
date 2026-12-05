import React from "react";
import { StatusBadge } from "../components/StatusBadge";
import type { EventRecord, WorkspaceSection } from "../types/api";

interface EventsViewProps {
  events: EventRecord[];
  onSelectEntity: (entityId: string, navigateTo?: WorkspaceSection) => void;
}

export const EventsView: React.FC<EventsViewProps> = ({ events, onSelectEntity }) => {
  return (
    <div className="ife-page" id="ife-events-page">
      <div className="ife-page-header">
        <div>
          <h2 className="ife-page-title">Operational Flood &amp; Infrastructure Events</h2>
          <p className="ife-page-subtitle">
            Spatiotemporal incidents linked to affected World Model entities and supporting source
            evidence.
          </p>
        </div>
      </div>

      <div style={{ display: "flex", flexDirection: "column", gap: "12px" }}>
        {events.map((ev) => (
          <article key={ev.id} className="ife-panel">
            <div
              style={{
                display: "flex",
                justifyContent: "space-between",
                alignItems: "flex-start",
                gap: "10px",
              }}
            >
              <div>
                <div className="ife-mono ife-muted">
                  {ev.id} · {ev.event_type} · Start: {ev.start_time.slice(0, 16).replace("T", " ")}Z
                  {ev.latitude !== null && ev.longitude !== null
                    ? ` · (${ev.latitude.toFixed(4)}°N, ${ev.longitude.toFixed(4)}°E)`
                    : ""}
                </div>
                <h3 style={{ margin: "4px 0 6px", fontSize: "14px" }}>{ev.title}</h3>
              </div>
              <StatusBadge status={ev.verification_status} />
            </div>

            <p className="ife-secondary" style={{ margin: "0 0 10px" }}>
              {ev.description}
            </p>

            <div className="ife-toolbar">
              <span className="ife-mono ife-muted">Affected Entities:</span>
              {ev.entity_ids.map((eid, idx) => (
                <button
                  key={eid}
                  type="button"
                  className="ife-btn sm"
                  onClick={() => onSelectEntity(eid)}
                >
                  {ev.entity_names[idx] || eid} ({eid})
                </button>
              ))}
              <span className="ife-mono ife-muted" style={{ marginLeft: "8px" }}>
                Sources: {ev.source_ids.join(", ")}
              </span>
            </div>
          </article>
        ))}
      </div>
    </div>
  );
};
