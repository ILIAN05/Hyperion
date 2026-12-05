# ADR-004: Sovereign Ion-Free CesiumJS Geospatial Strategy and Fallbacks

- **Status**: Accepted
- **Date**: 2026-12-04
- **Context**: CesiumJS defaults to Cesium ion cloud services requiring a proprietary access token. Our engineering principles prohibit mandatory paid or proprietary API dependencies and require resilience in restricted or offline environments.

## Decision

1. **Disable Cesium ion**: Set `Ion.defaultAccessToken = ""` prior to instantiating `Cesium.Viewer`, disable `baseLayerPicker`, `geocoder`, and `IonWorldTerrain`, and use `EllipsoidTerrainProvider`.
2. **Open Basemap + Offline Tactical Grid Fallback**:
   - Configure a primary open raster `UrlTemplateImageryProvider` (OpenStreetMap standard tiles with visible `© OpenStreetMap contributors` attribution) when network tile access is permitted.
   - Attach an automatic tile-error listener and always layer/fallback to Cesium's built-in `GridImageryProvider` over a dark navy globe base colour so the 3D globe remains completely navigable offline without external tile servers.
3. **WebGL Fallback Projection**: If a client environment lacks WebGL hardware/software context, render an interactive 2D equirectangular/local-basin SVG tactical map reading the exact same `/api/entities` GeoJSON geometries, filters, and selection callbacks.

## Consequences
- Zero external API keys or subscriptions required.
- Full 3D rotation, zoom, GeoJSON polygon/line rendering, marker picking, and `flyTo` work out of the box, with graceful degradation on restricted networks or headless clients.
