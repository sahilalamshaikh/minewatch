import {
  Map as MapLibreMap,
  Marker,
  NavigationControl,
  Popup,
  ScaleControl,
  type GeoJSONSource,
  type MapLayerMouseEvent,
  type MapMouseEvent,
} from "maplibre-gl";
import { useEffect, useRef, useState } from "react";
import type { BoundaryRecord } from "../types";

interface MapViewProps {
  boundaries: BoundaryRecord[];
  onPolygonReady?: (geometry: GeoJSON.Polygon) => void;
  className?: string;
}

const emptyCollection: GeoJSON.FeatureCollection = { type: "FeatureCollection", features: [] };

export function MapView({ boundaries, onPolygonReady, className = "" }: MapViewProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const mapRef = useRef<MapLibreMap | null>(null);
  const drawingRef = useRef(false);
  const markersRef = useRef<Marker[]>([]);
  const [mapReady, setMapReady] = useState(false);
  const [drawing, setDrawing] = useState(false);
  const [boundaryLayerVisible, setBoundaryLayerVisible] = useState(true);
  const [draftLayerVisible, setDraftLayerVisible] = useState(true);
  const [coordinates, setCoordinates] = useState<[number, number][]>([]);
  const [tileError, setTileError] = useState(false);

  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;
    const map = new MapLibreMap({
      container: containerRef.current,
      center: [78.9, 22.9],
      zoom: 4.25,
      minZoom: 3,
      style: {
        version: 8,
        sources: {
          satellite: {
            type: "raster",
            tiles: [
              "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
            ],
            tileSize: 256,
            attribution: "© Esri, Maxar, Earthstar Geographics",
          },
        },
        layers: [{ id: "satellite", type: "raster", source: "satellite" }],
      },
      maxZoom: 18,
    });
    mapRef.current = map;
    map.on("error", (event) => {
      if (event.error && String(event.error).toLowerCase().includes("tile")) {
        setTileError(true);
      }
    });
    map.addControl(new NavigationControl(), "top-right");
    map.addControl(new ScaleControl({ unit: "metric" }), "bottom-left");
    map.on("load", () => {
      map.addSource("site-boundaries", { type: "geojson", data: emptyCollection });
      map.addLayer({
        id: "site-boundaries-fill",
        type: "fill",
        source: "site-boundaries",
        paint: { "fill-color": "#1eae87", "fill-opacity": 0.22 },
      });
      map.addLayer({
        id: "site-boundaries-line",
        type: "line",
        source: "site-boundaries",
        paint: { "line-color": "#087b61", "line-width": 2 },
      });
      map.addSource("draft-boundary", { type: "geojson", data: emptyCollection });
      map.addLayer({
        id: "draft-boundary-fill",
        type: "fill",
        source: "draft-boundary",
        paint: { "fill-color": "#f0a64a", "fill-opacity": 0.25 },
      });
      map.addLayer({
        id: "draft-boundary-line",
        type: "line",
        source: "draft-boundary",
        paint: { "line-color": "#bd6a0d", "line-width": 2, "line-dasharray": [2, 1] },
      });
      map.on("click", "site-boundaries-fill", (event: MapLayerMouseEvent) => {
        if (drawingRef.current) return;
        const feature = map.queryRenderedFeatures(event.point, { layers: ["site-boundaries-fill"] })[0];
        if (!feature) return;
        const details = document.createElement("div");
        details.className = "feature-popup";
        const heading = document.createElement("strong");
        heading.textContent = "Boundary record";
        const status = document.createElement("p");
        status.textContent = `Verification: ${String(feature.properties?.verification_status ?? "unknown")}`;
        const source = document.createElement("p");
        source.textContent = `Source type: ${String(feature.properties?.source_type ?? "unknown")}`;
        const area = document.createElement("p");
        area.textContent = `Area: ${Number(feature.properties?.area_m2 ?? 0).toLocaleString()} m²`;
        details.append(heading, status, source, area);
        new Popup({ closeButton: true })
          .setLngLat(event.lngLat)
          .setDOMContent(details)
          .addTo(map);
      });
      map.on("mouseenter", "site-boundaries-fill", () => {
        if (!drawingRef.current) map.getCanvas().style.cursor = "pointer";
      });
      map.on("mouseleave", "site-boundaries-fill", () => {
        if (!drawingRef.current) map.getCanvas().style.cursor = "";
      });
      setMapReady(true);
    });
    map.on("click", (event: MapMouseEvent) => {
      if (drawingRef.current) {
        setCoordinates((current) => [...current, [event.lngLat.lng, event.lngLat.lat]]);
      }
    });
    return () => {
      markersRef.current.forEach((marker) => marker.remove());
      map.remove();
      mapRef.current = null;
    };
  }, []);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapReady) return;
    const source = map.getSource("site-boundaries") as GeoJSONSource;
    source.setData({
      type: "FeatureCollection",
      features: boundaries.map((boundary) => ({
        type: "Feature",
        properties: {
          id: boundary.id,
          site_id: boundary.site_id,
          source_type: boundary.source_type,
          verification_status: boundary.verification_status,
          area_m2: boundary.area_m2,
        },
        geometry: boundary.geometry,
      })),
    });
  }, [boundaries, mapReady]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapReady) return;
    if (map.getLayer("site-boundaries-fill")) {
      map.setLayoutProperty("site-boundaries-fill", "visibility", boundaryLayerVisible ? "visible" : "none");
      map.setLayoutProperty("site-boundaries-line", "visibility", boundaryLayerVisible ? "visible" : "none");
    }
    if (map.getLayer("draft-boundary-fill")) {
      map.setLayoutProperty("draft-boundary-fill", "visibility", draftLayerVisible ? "visible" : "none");
      map.setLayoutProperty("draft-boundary-line", "visibility", draftLayerVisible ? "visible" : "none");
    }
  }, [boundaryLayerVisible, draftLayerVisible, mapReady]);

  useEffect(() => {
    drawingRef.current = drawing;
    const map = mapRef.current;
    if (map) map.getCanvas().style.cursor = drawing ? "crosshair" : "";
    if (!drawing) {
      setCoordinates([]);
      markersRef.current.forEach((marker) => marker.remove());
      markersRef.current = [];
    }
  }, [drawing]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapReady) return;
    const closed = coordinates.length >= 3 ? [...coordinates, coordinates[0]] : coordinates;
    const source = map.getSource("draft-boundary") as GeoJSONSource;
    const geometry: GeoJSON.Geometry | null =
      coordinates.length >= 3
        ? { type: "Polygon", coordinates: [closed] }
        : coordinates.length >= 2
          ? { type: "LineString", coordinates }
          : null;
    source.setData(
      geometry
        ? { type: "Feature", properties: {}, geometry }
        : emptyCollection,
    );
    markersRef.current.forEach((marker) => marker.remove());
    markersRef.current = coordinates.map((coordinate, index) => {
      const marker = new Marker({ color: "#c8781c", draggable: true })
        .setLngLat(coordinate)
        .addTo(map);
      marker.on("dragend", () => {
        const point = marker.getLngLat();
        setCoordinates((current) =>
          current.map((item, currentIndex) =>
            currentIndex === index ? [point.lng, point.lat] : item,
          ),
        );
      });
      return marker;
    });
  }, [coordinates, mapReady]);

  const finishPolygon = () => {
    if (coordinates.length < 3) return;
    onPolygonReady?.({ type: "Polygon", coordinates: [[...coordinates, coordinates[0]]] });
    setDrawing(false);
  };

  return (
    <div className={`map-wrap ${className}`}>
      <div ref={containerRef} className="map-canvas" aria-label="Interactive map of India" />
      {mapReady && (
        <div className="layer-control">
          <label><input type="checkbox" checked={boundaryLayerVisible} onChange={(event) => setBoundaryLayerVisible(event.target.checked)} /> Boundary records</label>
          {onPolygonReady && <label><input type="checkbox" checked={draftLayerVisible} onChange={(event) => setDraftLayerVisible(event.target.checked)} /> Draft geometry</label>}
        </div>
      )}
      {tileError && (
        <div className="map-loading">
          Basemap tile fetch failed. Boundary and data layers can remain unavailable until tile access succeeds.
        </div>
      )}
      {onPolygonReady && (
        <div className="map-tools">
          {!drawing ? (
            <button className="button button-primary" onClick={() => setDrawing(true)}>
              Draw boundary
            </button>
          ) : (
            <>
              <span className="tool-hint">Click to add vertices; drag vertices to edit.</span>
              <button
                className="button button-light"
                onClick={() => setCoordinates((current) => current.slice(0, -1))}
                disabled={!coordinates.length}
              >
                Undo point
              </button>
              <button
                className="button button-primary"
                onClick={finishPolygon}
                disabled={coordinates.length < 3}
              >
                Use polygon
              </button>
              <button className="button button-light" onClick={() => setDrawing(false)}>
                Cancel
              </button>
            </>
          )}
        </div>
      )}
      <div className="map-attribution-note">Basemap © OpenStreetMap contributors. No mining or permission boundaries are preloaded.</div>
    </div>
  );
}
