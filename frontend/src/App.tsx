import React, { useCallback, useEffect, useState } from "react";
import { EntityInspector } from "./components/EntityInspector";
import { LeftNav } from "./components/LeftNav";
import { TopBar } from "./components/TopBar";
import { EventsView } from "./features/EventsView";
import { OverviewView } from "./features/OverviewView";
import { SettingsView } from "./features/SettingsView";
import { SourcesView } from "./features/SourcesView";
import { VerificationView } from "./features/VerificationView";
import { WorldModelView } from "./features/WorldModelView";
import { CesiumGlobeView } from "./globe/CesiumGlobeView";
import { KnowledgeGraphView } from "./graph/KnowledgeGraphView";
import { apiClient } from "./services/apiClient";
import { TimelineView } from "./timeline/TimelineView";
import type {
  ClaimRecord,
  DashboardSummary,
  EntityDetail,
  EntitySummary,
  EventRecord,
  HealthInfo,
  SourceRecord,
  VerificationSummary,
  WorkspaceSection,
} from "./types/api";

export const App: React.FC = () => {
  const [activeSection, setActiveSection] = useState<WorkspaceSection>("overview");
  const [leftNavCollapsed, setLeftNavCollapsed] = useState<boolean>(false);
  const [inspectorCollapsed, setInspectorCollapsed] = useState<boolean>(false);
  const [bottomTimelineOpen, setBottomTimelineOpen] = useState<boolean>(false);

  const [health, setHealth] = useState<HealthInfo | null>(null);
  const [dashboard, setDashboard] = useState<DashboardSummary | null>(null);
  const [entities, setEntities] = useState<EntitySummary[]>([]);
  const [sources, setSources] = useState<SourceRecord[]>([]);
  const [events, setEvents] = useState<EventRecord[]>([]);
  const [claims, setClaims] = useState<ClaimRecord[]>([]);
  const [verification, setVerification] = useState<VerificationSummary | null>(null);

  const [selectedEntityId, setSelectedEntityId] = useState<string | null>("ENT-BRG-001");
  const [selectedEntityDetail, setSelectedEntityDetail] = useState<EntityDetail | null>(null);
  const [inspectorLoading, setInspectorLoading] = useState<boolean>(false);
  const [refreshToken, setRefreshToken] = useState<number>(0);
  const [backendError, setBackendError] = useState<string | null>(null);

  const reloadCoreData = useCallback(async () => {
    setBackendError(null);
    try {
      const [hlth, dash, ents, srcs, evts, clms, ver] = await Promise.all([
        apiClient.getHealth(),
        apiClient.getDashboard(),
        apiClient.listEntities(),
        apiClient.listSources(),
        apiClient.listEvents(),
        apiClient.listClaims(),
        apiClient.getVerificationSummary(),
      ]);
      setHealth(hlth);
      setDashboard(dash);
      setEntities(ents);
      setSources(srcs);
      setEvents(evts);
      setClaims(clms);
      setVerification(ver);
      setRefreshToken((n) => n + 1);
    } catch (err) {
      setBackendError(
        err instanceof Error
          ? err.message
          : "Unable to connect to Intelligence Fusion Engine API on 127.0.0.1:8000."
      );
    }
  }, []);

  useEffect(() => {
    void reloadCoreData();
  }, [reloadCoreData]);

  useEffect(() => {
    if (!selectedEntityId) {
      setSelectedEntityDetail(null);
      return;
    }
    setInspectorLoading(true);
    apiClient
      .getEntityDetail(selectedEntityId)
      .then((detail) => setSelectedEntityDetail(detail))
      .catch(() => setSelectedEntityDetail(null))
      .finally(() => setInspectorLoading(false));
  }, [selectedEntityId, refreshToken]);

  const handleSelectEntity = useCallback(
    (entityId: string, navigateTo?: WorkspaceSection) => {
      setSelectedEntityId(entityId);
      setInspectorCollapsed(false);
      if (navigateTo) {
        setActiveSection(navigateTo);
      }
    },
    []
  );

  const contradictionCount = dashboard?.contradicted_claims_count ?? 0;

  return (
    <div className="ife-shell">
      <TopBar
        health={health}
        contradictionCount={contradictionCount}
        onSelectEntity={handleSelectEntity}
        onNavigate={setActiveSection}
        onRefreshAll={() => void reloadCoreData()}
      />

      <div className="ife-body">
        <LeftNav
          activeSection={activeSection}
          collapsed={leftNavCollapsed}
          contradictionCount={contradictionCount}
          onToggleCollapse={() => setLeftNavCollapsed((prev) => !prev)}
          onSelectSection={setActiveSection}
        />

        <div className="ife-center-stack">
          {backendError && (
            <div className="ife-brief-box alert" style={{ margin: "10px 14px 0" }}>
              <strong>Backend API Unavailable:</strong> {backendError}. Launch FastAPI via{" "}
              <code>./scripts/run_backend.sh</code> (bound to <code>127.0.0.1:8000</code>).
            </div>
          )}

          <main className="ife-workspace-main">
            {activeSection === "overview" && (
              <OverviewView
                dashboard={dashboard}
                onSelectEntity={handleSelectEntity}
                onNavigate={setActiveSection}
              />
            )}
            {activeSection === "globe" && (
              <CesiumGlobeView
                entities={entities}
                selectedEntityId={selectedEntityId}
                onSelectEntity={(eid) => handleSelectEntity(eid)}
              />
            )}
            {activeSection === "world_model" && (
              <WorldModelView
                entities={entities}
                sources={sources}
                ambiguousMatches={verification?.ambiguous_entity_matches || []}
                selectedEntityId={selectedEntityId}
                onSelectEntity={handleSelectEntity}
                onDataMutated={() => void reloadCoreData()}
              />
            )}
            {activeSection === "graph" && (
              <KnowledgeGraphView
                selectedEntityId={selectedEntityId}
                onSelectEntity={handleSelectEntity}
              />
            )}
            {activeSection === "sources" && (
              <SourcesView
                sources={sources}
                onDataMutated={() => void reloadCoreData()}
              />
            )}
            {activeSection === "events" && (
              <EventsView events={events} onSelectEntity={handleSelectEntity} />
            )}
            {activeSection === "verification" && (
              <VerificationView
                verification={verification}
                allClaims={claims}
                selectedEntityId={selectedEntityId}
                onSelectEntity={handleSelectEntity}
                onDataMutated={() => void reloadCoreData()}
              />
            )}
            {activeSection === "timeline" && (
              <TimelineView
                selectedEntityId={selectedEntityId}
                refreshToken={refreshToken}
                onSelectEntity={handleSelectEntity}
              />
            )}
            {activeSection === "settings" && (
              <SettingsView
                health={health}
                onDataMutated={() => void reloadCoreData()}
              />
            )}
          </main>

          {activeSection !== "timeline" && (
            <section className="ife-bottom-drawer" aria-label="Collapsible activity timeline">
              <div className="ife-bottom-drawer-header">
                <span>CHRONOLOGICAL ACTIVITY STREAM (OBSERVED VS INGESTED)</span>
                <div style={{ display: "flex", gap: "8px" }}>
                  <button
                    type="button"
                    className="ife-btn sm"
                    onClick={() => setActiveSection("timeline")}
                  >
                    Full Timeline
                  </button>
                  <button
                    id="ife-toggle-bottom-timeline-btn"
                    type="button"
                    className="ife-btn sm"
                    onClick={() => setBottomTimelineOpen((prev) => !prev)}
                  >
                    {bottomTimelineOpen ? "Hide Drawer" : "Expand Drawer"}
                  </button>
                </div>
              </div>
              {bottomTimelineOpen && (
                <div className="ife-bottom-drawer-content">
                  <TimelineView
                    compact
                    selectedEntityId={selectedEntityId}
                    refreshToken={refreshToken}
                    onSelectEntity={handleSelectEntity}
                  />
                </div>
              )}
            </section>
          )}
        </div>

        <EntityInspector
          entity={selectedEntityDetail}
          loading={inspectorLoading}
          collapsed={inspectorCollapsed}
          onToggleCollapse={() => setInspectorCollapsed((prev) => !prev)}
          onSelectEntity={(eid) => handleSelectEntity(eid)}
          onNavigateWithEntity={(eid, sec) => handleSelectEntity(eid, sec)}
        />
      </div>
    </div>
  );
};
