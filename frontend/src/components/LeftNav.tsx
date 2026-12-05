import React from "react";
import type { WorkspaceSection } from "../types/api";

interface LeftNavProps {
  activeSection: WorkspaceSection;
  collapsed: boolean;
  contradictionCount: number;
  onToggleCollapse: () => void;
  onSelectSection: (section: WorkspaceSection) => void;
}

const NAV_ITEMS: Array<{
  id: WorkspaceSection;
  code: string;
  label: string;
}> = [
  { id: "overview", code: "01", label: "Overview" },
  { id: "globe", code: "02", label: "Global View" },
  { id: "world_model", code: "03", label: "World Model" },
  { id: "graph", code: "04", label: "Knowledge Graph" },
  { id: "sources", code: "05", label: "Sources" },
  { id: "events", code: "06", label: "Events" },
  { id: "verification", code: "07", label: "Verification" },
  { id: "timeline", code: "08", label: "Timeline" },
  { id: "settings", code: "09", label: "Settings" },
];

export const LeftNav: React.FC<LeftNavProps> = ({
  activeSection,
  collapsed,
  contradictionCount,
  onToggleCollapse,
  onSelectSection,
}) => {
  return (
    <nav
      className={`ife-leftnav ${collapsed ? "collapsed" : ""}`}
      aria-label="Primary workstation navigation"
    >
      <ul className="ife-nav-list">
        {NAV_ITEMS.map((item) => {
          const isActive = activeSection === item.id;
          return (
            <li key={item.id}>
              <button
                id={`ife-nav-${item.id}`}
                type="button"
                className={`ife-nav-btn ${isActive ? "active" : ""}`}
                onClick={() => onSelectSection(item.id)}
                title={item.label}
              >
                <span className="ife-nav-btn-left">
                  <span className="ife-nav-code">{item.code}</span>
                  {!collapsed && <span>{item.label}</span>}
                </span>
                {!collapsed && item.id === "verification" && contradictionCount > 0 && (
                  <span className="ife-badge contradicted">{contradictionCount}</span>
                )}
              </button>
            </li>
          );
        })}
      </ul>

      <div className="ife-nav-footer">
        <button
          id="ife-leftnav-collapse-btn"
          type="button"
          className="ife-btn sm"
          style={{ width: "100%", justifyContent: "center" }}
          onClick={onToggleCollapse}
          title={collapsed ? "Expand navigation" : "Collapse navigation"}
        >
          {collapsed ? "»" : "« Collapse"}
        </button>
      </div>
    </nav>
  );
};
