import React, { useEffect, useMemo, useRef, useState } from "react";
import {
  Cartesian2,
  Cartesian3,
  Color,
  ColorMaterialProperty,
  ConstantProperty,
  Credit,
  EllipsoidTerrainProvider,
  GridImageryProvider,
  ImageryLayer,
  Ion,
  LabelStyle,
  Math as CesiumMath,
  PolygonHierarchy,
  ScreenSpaceEventHandler,
  ScreenSpaceEventType,
  UrlTemplateImageryProvider,
  VerticalOrigin,
  Viewer,
  defined,
} from "cesium";
import "cesium/Build/Cesium/Widgets/widgets.css";
import type { EntitySummary, EntityType, VerificationStatus } from "../types/api";

// Explicitly disable proprietary Cesium ion dependency (ADR-004)
Ion.defaultAccessToken = "";

interface CesiumGlobeViewProps {
  entities: EntitySummary[];
  selectedEntityId: string | null;
  onSelectEntity: (entityId: string) => void;
}

const BASIN_CENTER = { lon: 4.782, lat: 50.961, height: 8200 };

function statusCssColor(status: VerificationStatus | string, hasContradiction: boolean): string {
  if (hasContradiction || status === "CONTRADICTED") return "#f87171";
  if (status === "SUPPORTED") return "#2dd4bf";
  if (status === "UNCERTAIN" || status === "UNREVIEWED") return "#fbbf24";
  return "#94a3b8";
}

function flattenLonLatPairs(coords: unknown, geomType: string): Array<[number, number]> {
  if (!Array.isArray(coords)) return [];
  if (geomType === "Point" && coords.length >= 2) {
    return [[Number(coords[0]), Number(coords[1])]];
  }
  if (geomType === "LineString") {
    return coords
      .filter((pt): pt is [number, number] => Array.isArray(pt) && pt.length >= 2)
      .map((pt) => [Number(pt[0]), Number(pt[1])]);
  }
  if (geomType === "Polygon" && Array.isArray(coords[0])) {
    return (coords[0] as unknown[])
      .filter((pt): pt is [number, number] => Array.isArray(pt) && pt.length >= 2)
      .map((pt) => [Number(pt[0]), Number(pt[1])]);
  }
  return [];
}

export const CesiumGlobeView: React.FC<CesiumGlobeViewProps> = ({
  entities,
  selectedEntityId,
  onSelectEntity,
}) => {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const viewerRef = useRef<Viewer | null>(null);

  const [typeFilter, setTypeFilter] = useState<string>("ALL");
  const [statusFilter, setStatusFilter] = useState<string>("ALL");
  const [basemapMode, setBasemapMode] = useState<"OSM" | "OFFLINE_GRID">("OSM");
  const [webglUnavailableReason, setWebglUnavailableReason] = useState<string | null>(null);
  const [tileFallbackNotice, setTileFallbackNotice] = useState<string | null>(null);

  const filteredEntities = useMemo(() => {
    return entities.filter((ent) => {
      if (typeFilter !== "ALL" && ent.entity_type !== typeFilter) return false;
      if (statusFilter !== "ALL" && ent.primary_verification_status !== statusFilter) return false;
      return ent.geometry_geojson !== null;
    });
  }, [entities, typeFilter, statusFilter]);

  // Initialise CesiumJS Viewer once
  useEffect(() => {
    if (!containerRef.current || viewerRef.current) return;

    try {
      const gridProvider = new GridImageryProvider({
        cells: 8,
        color: Color.fromCssColorString("#243b55"),
        glowColor: Color.fromCssColorString("#0f172a"),
        backgroundColor: Color.fromCssColorString("#09111e"),
      });

      const viewer = new Viewer(containerRef.current, {
        baseLayer: new ImageryLayer(gridProvider),
        terrainProvider: new EllipsoidTerrainProvider(),
        animation: false,
        timeline: false,
        baseLayerPicker: false,
        geocoder: false,
        homeButton: false,
        sceneModePicker: false,
        navigationHelpButton: false,
        fullscreenButton: false,
        infoBox: false,
        selectionIndicator: false,
        creditContainer: document.createElement("div"),
      });

      viewer.scene.globe.baseColor = Color.fromCssColorString("#09111e");
      viewer.scene.backgroundColor = Color.fromCssColorString("#060a10");

      viewer.camera.setView({
        destination: Cartesian3.fromDegrees(
          BASIN_CENTER.lon,
          BASIN_CENTER.lat - 0.032,
          BASIN_CENTER.height
        ),
        orientation: {
          heading: CesiumMath.toRadians(0),
          pitch: CesiumMath.toRadians(-52),
          roll: 0,
        },
      });

      const handler = new ScreenSpaceEventHandler(viewer.scene.canvas);
      handler.setInputAction((movement: { position: Cartesian2 }) => {
        const picked = viewer.scene.pick(movement.position);
        if (defined(picked) && picked.id && typeof picked.id.id === "string") {
          onSelectEntity(picked.id.id);
        }
      }, ScreenSpaceEventType.LEFT_CLICK);

      viewerRef.current = viewer;

      return () => {
        handler.destroy();
        viewer.destroy();
        viewerRef.current = null;
      };
    } catch (err) {
      const msg = err instanceof Error ? err.message : "WebGL initialisation failed.";
      setWebglUnavailableReason(msg);
      return undefined;
    }
  }, [onSelectEntity]);

  // Manage OSM open raster layer vs Offline Tactical Grid layer
  useEffect(() => {
    const viewer = viewerRef.current;
    if (!viewer) return;

    // Keep base index 0 (GridImageryProvider) always present underneath
    while (viewer.imageryLayers.length > 1) {
      const topLayer = viewer.imageryLayers.get(viewer.imageryLayers.length - 1);
      viewer.imageryLayers.remove(topLayer, true);
    }

    if (basemapMode === "OSM") {
      const tileTemplate =
        (import.meta.env.VITE_OSM_TILE_URL as string | undefined) ||
        "https://tile.openstreetmap.org/{z}/{x}/{y}.png";
      const osmProvider = new UrlTemplateImageryProvider({
        url: tileTemplate,
        maximumLevel: 18,
        credit: new Credit("© OpenStreetMap contributors (ODbL)"),
      });
      let errorReported = false;
      osmProvider.errorEvent.addEventListener(() => {
        if (!errorReported) {
          errorReported = true;
          setTileFallbackNotice(
            "External OSM tiles unreachable — rendering offline WGS84 graticule basemap."
          );
          setBasemapMode("OFFLINE_GRID");
        }
      });
      const layer = viewer.imageryLayers.addImageryProvider(osmProvider);
      layer.alpha = 0.72;
      layer.brightness = 0.62;
      layer.contrast = 1.15;
      layer.saturation = 0.25;
    }
  }, [basemapMode]);

  // Synchronise backend GeoJSON geometries & markers into Cesium entities
  useEffect(() => {
    const viewer = viewerRef.current;
    if (!viewer) return;

    viewer.entities.removeAll();

    for (const ent of filteredEntities) {
      if (!ent.geometry_geojson) continue;
      const gType = ent.geometry_geojson.type;
      const hex = statusCssColor(ent.primary_verification_status, ent.has_contradiction);
      const cesiumColor = Color.fromCssColorString(hex);
      const isSelected = ent.id === selectedEntityId;

      if (gType === "Point") {
        const pts = flattenLonLatPairs(ent.geometry_geojson.coordinates, "Point");
        if (pts.length === 0) continue;
        const [lon, lat] = pts[0];
        viewer.entities.add({
          id: ent.id,
          name: ent.name,
          position: Cartesian3.fromDegrees(lon, lat, 12),
          point: {
            pixelSize: isSelected ? 14 : 10,
            color: cesiumColor,
            outlineColor: Color.fromCssColorString(isSelected ? "#ffffff" : "#080c12"),
            outlineWidth: isSelected ? 3 : 2,
          },
          label: {
            text: `${ent.name} [${ent.entity_type}]`,
            font: "11px JetBrains Mono, monospace",
            style: LabelStyle.FILL_AND_OUTLINE,
            fillColor: Color.fromCssColorString("#e5ebf3"),
            outlineColor: Color.fromCssColorString("#080c12"),
            outlineWidth: 3,
            verticalOrigin: VerticalOrigin.BOTTOM,
            pixelOffset: new Cartesian2(0, -14),
            distanceDisplayCondition: undefined,
          },
        });
      } else if (gType === "LineString") {
        const pts = flattenLonLatPairs(ent.geometry_geojson.coordinates, "LineString");
        if (pts.length < 2) continue;
        const flatDegrees = pts.flatMap(([lon, lat]) => [lon, lat]);
        const lineColor =
          ent.entity_type === "RIVER"
            ? Color.fromCssColorString("#38bdf8")
            : cesiumColor;
        viewer.entities.add({
          id: ent.id,
          name: ent.name,
          position:
            ent.centroid_lon !== null && ent.centroid_lat !== null
              ? Cartesian3.fromDegrees(ent.centroid_lon, ent.centroid_lat, 8)
              : undefined,
          polyline: {
            positions: Cartesian3.fromDegreesArray(flatDegrees),
            width: isSelected ? 6 : ent.entity_type === "RIVER" ? 4.5 : 3,
            material: new ColorMaterialProperty(lineColor),
            clampToGround: true,
          },
          label:
            ent.centroid_lon !== null && ent.centroid_lat !== null
              ? {
                  text: ent.name,
                  font: "10.5px JetBrains Mono, monospace",
                  fillColor: Color.fromCssColorString("#cbd5e1"),
                  style: LabelStyle.FILL_AND_OUTLINE,
                  outlineColor: Color.fromCssColorString("#080c12"),
                  outlineWidth: 2,
                }
              : undefined,
        });
      } else if (gType === "Polygon") {
        const pts = flattenLonLatPairs(ent.geometry_geojson.coordinates, "Polygon");
        if (pts.length < 3) continue;
        const flatDegrees = pts.flatMap(([lon, lat]) => [lon, lat]);
        viewer.entities.add({
          id: ent.id,
          name: ent.name,
          position:
            ent.centroid_lon !== null && ent.centroid_lat !== null
              ? Cartesian3.fromDegrees(ent.centroid_lon, ent.centroid_lat, 10)
              : undefined,
          polygon: {
            hierarchy: new ConstantProperty(
              new PolygonHierarchy(Cartesian3.fromDegreesArray(flatDegrees))
            ),
            material: new ColorMaterialProperty(cesiumColor.withAlpha(isSelected ? 0.42 : 0.24)),
            outline: true,
            outlineColor: cesiumColor,
            height: 2,
          },
          label:
            ent.centroid_lon !== null && ent.centroid_lat !== null
              ? {
                  text: ent.name,
                  font: "10.5px JetBrains Mono, monospace",
                  fillColor: Color.fromCssColorString("#fbbf24"),
                  style: LabelStyle.FILL_AND_OUTLINE,
                  outlineColor: Color.fromCssColorString("#080c12"),
                  outlineWidth: 3,
                }
              : undefined,
        });
      }
    }
  }, [filteredEntities, selectedEntityId]);

  // Fly to selected entity when changed
  useEffect(() => {
    const viewer = viewerRef.current;
    if (!viewer || !selectedEntityId) return;
    const target = entities.find((e) => e.id === selectedEntityId);
    if (!target || target.centroid_lon === null || target.centroid_lat === null) return;

    viewer.camera.flyTo({
      destination: Cartesian3.fromDegrees(
        target.centroid_lon,
        target.centroid_lat - 0.012,
        2900
      ),
      orientation: {
        heading: CesiumMath.toRadians(0),
        pitch: CesiumMath.toRadians(-50),
        roll: 0,
      },
      duration: 0.9,
    });
  }, [selectedEntityId, entities]);

  const resetCamera = () => {
    const viewer = viewerRef.current;
    if (!viewer) return;
    viewer.camera.flyTo({
      destination: Cartesian3.fromDegrees(
        BASIN_CENTER.lon,
        BASIN_CENTER.lat - 0.032,
        BASIN_CENTER.height
      ),
      orientation: {
        heading: 0,
        pitch: CesiumMath.toRadians(-52),
        roll: 0,
      },
      duration: 0.8,
    });
  };

  const entityTypes: Array<"ALL" | EntityType> = [
    "ALL",
    "BRIDGE",
    "ROAD",
    "RIVER",
    "WATER_SENSOR",
    "WEATHER_STATION",
    "FLOOD_ZONE",
    "FACILITY",
  ];

  const statuses: Array<"ALL" | VerificationStatus> = [
    "ALL",
    "CONTRADICTED",
    "UNCERTAIN",
    "UNREVIEWED",
    "SUPPORTED",
  ];

  return (
    <div className="ife-viewport-wrap" id="ife-cesium-globe-workspace">
      <div className="ife-viewport-overlay-top">
        <div className="ife-viewport-card">
          <div style={{ display: "flex", alignItems: "center", gap: "8px", flexWrap: "wrap" }}>
            <span className="ife-mono" style={{ color: "var(--amber-fg)", fontWeight: 600 }}>
              SYNTHETIC DATASET: VALDEREN FLOOD BASIN
            </span>
            <span className="ife-mono ife-muted">
              Showing {filteredEntities.length} / {entities.length} geospatial entities
            </span>
          </div>
          <div className="ife-toolbar" style={{ marginTop: "7px" }}>
            <label className="ife-mono ife-muted" htmlFor="globe-type-filter">
              Type:
            </label>
            <select
              id="globe-type-filter"
              className="ife-select"
              value={typeFilter}
              onChange={(e) => setTypeFilter(e.target.value)}
            >
              {entityTypes.map((t) => (
                <option key={t} value={t}>
                  {t}
                </option>
              ))}
            </select>

            <label className="ife-mono ife-muted" htmlFor="globe-status-filter">
              Verification:
            </label>
            <select
              id="globe-status-filter"
              className="ife-select"
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
            >
              {statuses.map((st) => (
                <option key={st} value={st}>
                  {st}
                </option>
              ))}
            </select>

            <button
              type="button"
              className="ife-btn sm"
              onClick={() =>
                setBasemapMode((prev) => (prev === "OSM" ? "OFFLINE_GRID" : "OSM"))
              }
            >
              Basemap: {basemapMode === "OSM" ? "OSM Open Tiles" : "Offline WGS84 Grid"}
            </button>

            <button type="button" className="ife-btn sm" onClick={resetCamera}>
              Reset Basin View
            </button>
          </div>
          {tileFallbackNotice && (
            <div className="ife-mono ife-muted" style={{ marginTop: "5px" }}>
              {tileFallbackNotice}
            </div>
          )}
        </div>

        <div className="ife-viewport-card ife-mono" style={{ fontSize: "10.5px" }}>
          <div>
            <span style={{ color: "#2dd4bf" }}>●</span> SUPPORTED &nbsp;
            <span style={{ color: "#fbbf24" }}>●</span> UNCERTAIN/UNREVIEWED &nbsp;
            <span style={{ color: "#f87171" }}>●</span> CONTRADICTED
          </div>
          <div className="ife-muted" style={{ marginTop: "3px" }}>
            Ion-Free Mode · © OpenStreetMap contributors / Local WGS84 Grid
          </div>
        </div>
      </div>

      {!webglUnavailableReason ? (
        <div
          ref={containerRef}
          id="ife-cesium-canvas-host"
          style={{ width: "100%", flex: 1, minHeight: "480px" }}
        />
      ) : (
        /* Meaningful 2D SVG Geospatial Fallback when WebGL is unavailable (Section 9) */
        <div
          id="ife-globe-2d-fallback"
          style={{
            flex: 1,
            background: "#070d17",
            display: "flex",
            flexDirection: "column",
            padding: "76px 16px 16px",
          }}
        >
          <div className="ife-mono ife-muted" style={{ marginBottom: "8px" }}>
            2D WGS84 Tactical Fallback Active (WebGL unavailable in client: {webglUnavailableReason})
          </div>
          <svg
            viewBox="0 0 900 500"
            style={{
              width: "100%",
              flex: 1,
              border: "1px solid var(--border-hairline)",
              background: "#09111e",
            }}
          >
            {filteredEntities.map((ent) => {
              if (!ent.geometry_geojson) return null;
              const toXY = (lon: number, lat: number): [number, number] => {
                const x = ((lon - 4.735) / (4.83 - 4.735)) * 840 + 30;
                const y = 470 - ((lat - 50.94) / (50.982 - 50.94)) * 440;
                return [x, y];
              };
              const stroke = statusCssColor(
                ent.primary_verification_status,
                ent.has_contradiction
              );

              if (ent.geometry_geojson.type === "Polygon") {
                const pts = flattenLonLatPairs(ent.geometry_geojson.coordinates, "Polygon")
                  .map(([lon, lat]) => toXY(lon, lat).join(","))
                  .join(" ");
                return (
                  <polygon
                    key={ent.id}
                    points={pts}
                    fill={stroke}
                    fillOpacity={0.22}
                    stroke={stroke}
                    strokeWidth={1.5}
                    style={{ cursor: "pointer" }}
                    onClick={() => onSelectEntity(ent.id)}
                  />
                );
              }
              if (ent.geometry_geojson.type === "LineString") {
                const pts = flattenLonLatPairs(ent.geometry_geojson.coordinates, "LineString")
                  .map(([lon, lat]) => toXY(lon, lat).join(","))
                  .join(" ");
                return (
                  <polyline
                    key={ent.id}
                    points={pts}
                    fill="none"
                    stroke={ent.entity_type === "RIVER" ? "#38bdf8" : stroke}
                    strokeWidth={ent.entity_type === "RIVER" ? 3.5 : 2}
                    style={{ cursor: "pointer" }}
                    onClick={() => onSelectEntity(ent.id)}
                  />
                );
              }
              if (ent.centroid_lon !== null && ent.centroid_lat !== null) {
                const [cx, cy] = toXY(ent.centroid_lon, ent.centroid_lat);
                return (
                  <g
                    key={ent.id}
                    style={{ cursor: "pointer" }}
                    onClick={() => onSelectEntity(ent.id)}
                  >
                    <circle
                      cx={cx}
                      cy={cy}
                      r={ent.id === selectedEntityId ? 8 : 5.5}
                      fill={stroke}
                      stroke="#ffffff"
                      strokeWidth={ent.id === selectedEntityId ? 2 : 0.8}
                    />
                    <text
                      x={cx + 8}
                      y={cy + 3}
                      fill="#cbd5e1"
                      fontSize="10"
                      fontFamily="monospace"
                    >
                      {ent.name}
                    </text>
                  </g>
                );
              }
              return null;
            })}
          </svg>
        </div>
      )}
    </div>
  );
};
