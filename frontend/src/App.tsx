import { useEffect, useMemo, useState, type FormEvent, type ReactNode } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { api } from "./services/api";
import type {
  BoundaryRecord,
  CoverageSummary,
  Overview,
  PageKey,
  Permission,
  Site,
} from "./types";
import { MapView } from "./components/MapView";

const navItems: Array<{ key: PageKey; label: string; section: string }> = [
  { key: "overview", label: "National overview", section: "Workspace" },
  { key: "sites", label: "Mining sites", section: "Workspace" },
  { key: "map", label: "Interactive map", section: "Explore" },
  { key: "visual-explorer", label: "Mining Area Visual Explorer", section: "Explore" },
  { key: "boundaries", label: "Boundary management", section: "Records" },
  { key: "permissions", label: "Permissions", section: "Records" },
  { key: "monitoring", label: "Satellite monitoring", section: "Analysis" },
  { key: "analytics", label: "Analytics", section: "Analysis" },
  { key: "diagnostics", label: "Data diagnostics", section: "System" },
  { key: "reports", label: "Reports", section: "System" },
];

function useResource<T>(load: () => Promise<T>) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const reload = async () => {
    setLoading(true);
    setError("");
    try {
      setData(await load());
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Request failed");
    } finally {
      setLoading(false);
    }
  };
  useEffect(() => { void reload(); }, []);
  return { data, error, loading, reload };
}

function App() {
  const [page, setPage] = useState<PageKey>("overview");
  const active = navItems.find((item) => item.key === page);
  const sections = [...new Set(navItems.map((item) => item.section))];

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-mark">M</div>
          <div>
            <div className="brand-name">MineWatch</div>
            <div className="brand-subtitle">SURFACE CHANGE MONITOR</div>
          </div>
        </div>
        <div className="nav-caption">MONITORING WORKSPACE</div>
        {sections.map((section) => (
          <div className="nav-section" key={section}>
            <div className="nav-section-label">{section}</div>
            {navItems.filter((item) => item.section === section).map((item) => (
              <button
                className={`nav-link ${page === item.key ? "active" : ""}`}
                key={item.key}
                onClick={() => setPage(item.key)}
              >
                <span className="nav-dot" />
                {item.label}
              </button>
            ))}
          </div>
        ))}
        <div className="sidebar-foot">
          <span className="status-dot" />
          Research mode · India
        </div>
      </aside>
      <main className="main-area">
        <header className="topbar">
          <div className="breadcrumbs">MineWatch <span>/</span> {active?.label}</div>
          <div className="topbar-meta"><span className="status-pill">No live monitoring</span></div>
        </header>
        <div className="page-content">
          {page === "overview" && <OverviewPage onOpenMap={() => setPage("map")} />}
          {page === "sites" && <SitesPage />}
          {page === "map" && <InteractiveMapPage />}
          {page === "visual-explorer" && <MiningAreaVisualExplorer />}
          {page === "boundaries" && <BoundariesPage />}
          {page === "permissions" && <PermissionsPage />}
          {page === "monitoring" && <MonitoringPage />}
          {page === "analytics" && <AnalyticsPage />}
          {page === "diagnostics" && <DiagnosticsPage />}
          {page === "reports" && <ReportsPage />}
        </div>
      </main>
    </div>
  );
}

function PageTitle({ eyebrow, title, description, action }: { eyebrow: string; title: string; description: string; action?: ReactNode }) {
  return (
    <div className="page-title-row">
      <div>
        <div className="eyebrow">{eyebrow}</div>
        <h1>{title}</h1>
        <p className="page-description">{description}</p>
      </div>
      {action}
    </div>
  );
}

function OverviewPage({ onOpenMap }: { onOpenMap: () => void }) {
  const { data, error, loading, reload } = useResource<Overview>(api.overview);
  const cards = useMemo(
    () => [
      { label: "States with records", value: data?.states_with_records },
      { label: "Districts with records", value: data?.districts_with_records },
      { label: "Mining sites", value: data?.registered_sites },
      { label: "Satellite observations", value: data?.catalogued_observations },
    ],
    [data],
  );
  return (
    <>
      <PageTitle eyebrow="NATIONAL MONITORING" title="Surface change overview" description="A transparent view of registered records and processing activity. No mining sites or monitoring results are preloaded." action={<button className="button button-light" onClick={onOpenMap}>Open map ↗</button>} />
      {error && <ErrorBanner message={error} onRetry={() => void reload()} />}
      <div className="metric-grid">
        {cards.map((card) => (
          <div className="metric-card" key={card.label}>
            <span className="metric-label">{card.label}</span>
            <strong>{loading ? "—" : card.value ?? "—"}</strong>
            <span className="metric-note">{loading ? "Loading" : card.value === 0 ? "No records yet" : "Current database count"}</span>
          </div>
        ))}
      </div>
      <div className="content-grid">
        <section className="panel map-panel">
          <div className="panel-heading">
            <div><h2>India monitoring map</h2><p>Only imported and recorded layers appear here.</p></div>
            <button className="text-button" onClick={onOpenMap}>Expand map →</button>
          </div>
          <InteractiveMap compact />
        </section>
        <section className="panel">
          <div className="panel-heading"><div><h2>Research integrity</h2><p>How to interpret MineWatch outputs</p></div></div>
          <div className="integrity-item"><span className="legend-mark candidate" /><div><strong>Disturbance candidate</strong><p>Satellite-derived surface change that requires validation.</p></div></div>
          <div className="integrity-item"><span className="legend-mark verified" /><div><strong>Verified record</strong><p>Boundary or permission supported by reviewed source evidence.</p></div></div>
          <div className="integrity-item"><span className="legend-mark review" /><div><strong>Potential inconsistency</strong><p>A review flag, not a finding of illegality.</p></div></div>
          <div className="notice-box">Satellite-detected disturbance alone does not establish whether mining is authorized.</div>
        </section>
      </div>
      <section className="panel activity-panel">
        <div className="panel-heading"><div><h2>Monitoring activity</h2><p>Actual processing jobs and validated outputs will appear here.</p></div></div>
        <EmptyState title={data?.processing_jobs ? "Processing records available" : "No monitoring jobs yet"} description={data?.processing_jobs ? "Review job details in the monitoring workspace." : "Create a site and verify its data sources before requesting analysis."} />
      </section>
    </>
  );
}

function InteractiveMap({ compact = false, onPolygonReady }: { compact?: boolean; onPolygonReady?: (geometry: GeoJSON.Polygon) => void }) {
  const { data, error, loading } = useResource<BoundaryRecord[]>(api.boundaries);
  return (
    <div>
      {error && <div className="inline-warning">Boundary layer unavailable: {error}</div>}
      {loading && <div className="map-loading">Loading boundary records…</div>}
      <MapView boundaries={data ?? []} onPolygonReady={onPolygonReady} className={compact ? "map-compact" : ""} />
    </div>
  );
}

function MiningAreaVisualExplorer() {
  const { data, error, loading, reload } = useResource<Record<string, unknown>>(api.visualExplorer);
  const satellite = (data?.satellite as Record<string, unknown> | undefined);
  const previews = Array.isArray(satellite?.previews) ? satellite.previews as string[] : [];
  const [selectedLayer, setSelectedLayer] = useState("RGB before");

  const previewName =
    selectedLayer === "RGB before" ? "s2_before_rgb.png" :
    selectedLayer === "RGB after" ? "s2_after_rgb.png" :
    selectedLayer === "NDVI" ? "ndvi.png" :
    selectedLayer === "BSI" ? "bsi.png" :
    selectedLayer === "NDVI change" ? "ndvi_change.png" :
    "bsi_change.png";

  return (
    <>
      <PageTitle
        eyebrow="GEOSPATIAL VISUALISER"
        title="Mining Area Visual Explorer"
        description="Real Phase 6B Sentinel-2 screening products. No mine boundary, DEM, repeat elevation or excavation-depth evidence is claimed."
        action={<button className="button button-light" onClick={() => void reload()}>Refresh data status</button>}
      />
      {error && <ErrorBanner message={error} onRetry={() => void reload()} />}
      {loading ? (
        <section className="panel"><div className="empty-state"><strong>Loading real-data availability…</strong></div></section>
      ) : (
        <>
          <div className="split-layout visual-explorer-layout">
            <aside className="panel visual-layer-panel">
              <div className="panel-heading"><div><h2>Available layers</h2><p>Source-controlled real products</p></div></div>
              <button className={`visual-layer-button ${selectedLayer === "RGB before" ? "active" : ""}`} onClick={() => setSelectedLayer("RGB before")}>Sentinel-2 RGB · before</button>
              <button className={`visual-layer-button ${selectedLayer === "RGB after" ? "active" : ""}`} onClick={() => setSelectedLayer("RGB after")}>Sentinel-2 RGB · after</button>
              <button className={`visual-layer-button ${selectedLayer === "NDVI" ? "active" : ""}`} onClick={() => setSelectedLayer("NDVI")}>NDVI temporal composite</button>
              <button className={`visual-layer-button ${selectedLayer === "BSI" ? "active" : ""}`} onClick={() => setSelectedLayer("BSI")}>BSI temporal composite</button>
              <button className={`visual-layer-button ${selectedLayer === "NDVI change" ? "active" : ""}`} onClick={() => setSelectedLayer("NDVI change")}>NDVI change</button>
              <button className={`visual-layer-button ${selectedLayer === "BSI change" ? "active" : ""}`} onClick={() => setSelectedLayer("BSI change")}>BSI change</button>
              <div className="visual-unavailable"><strong>Terrain 3D</strong><p>Unavailable — no real DEM raster.</p></div>
              <div className="visual-unavailable"><strong>Excavation depth</strong><p>Unavailable — no baseline and repeat elevation evidence.</p></div>
              <div className="visual-unavailable"><strong>Permission overlay</strong><p>Unavailable — no verified mine boundary or permission.</p></div>
            </aside>

            <section className="panel visual-map-panel">
              <div className="panel-heading">
                <div><h2>{selectedLayer}</h2><p>EPSG:32645 · 20 m Phase 6B screening grid</p></div>
              </div>
              {previews.includes(previewName) ? (
                <div className="visual-preview">
                  <img src={`/phase9/previews/${previewName}`} alt={`Real ${selectedLayer} preview`} />
                </div>
              ) : (
                <EmptyState title="Preview unavailable" description="No real preview asset is registered for this layer." />
              )}
            </section>

            <aside className="panel visual-inspector">
              <div className="panel-heading"><div><h2>Selected layer information</h2></div></div>
              <dl>
                <dt>Source</dt><dd>{String(satellite?.source ?? "Unavailable")}</dd>
                <dt>Observation dates</dt>
                <dd>{Array.isArray(satellite?.observation_dates) ? satellite.observation_dates.join(" · ") : "Unavailable"}</dd>
                <dt>Site geometry</dt><dd>Administrative 5 km screening subset only</dd>
                <dt>Mine boundary</dt><dd>Not registered</dd>
                <dt>Terrain elevation</dt><dd>Unavailable</dd>
                <dt>Excavation depth</dt><dd>Actual excavation depth cannot currently be estimated because suitable elevation evidence is unavailable.</dd>
                <dt>Permission status</dt><dd>Awaiting independent verification</dd>
              </dl>
            </aside>
          </div>
        </>
      )}
    </>
  );
}

function InteractiveMapPage() {
  return (
    <>
      <PageTitle eyebrow="GEOSPATIAL EXPLORER" title="Interactive map" description="Navigate India and inspect only data that has been imported into MineWatch." />
      <section className="panel"><div className="map-page-legend"><span><i className="legend-mark verified" /> Boundary record (status shown in details)</span><span className="muted">No administrative or mining boundaries are preloaded.</span></div><InteractiveMap /></section>
    </>
  );
}

function SitesPage() {
  const { data: sites, error, loading, reload } = useResource<Site[]>(api.sites);
  const [name, setName] = useState("");
  const [commodity, setCommodity] = useState("");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const create = async (event: FormEvent) => {
    event.preventDefault();
    setBusy(true);
    setMessage("");
    try {
      await api.createSite({ name, commodity: commodity || undefined });
      setName("");
      setCommodity("");
      setMessage("Site record created as operator-entered and unverified.");
      await reload();
    } catch (reason) {
      setMessage(reason instanceof Error ? reason.message : "Site could not be created");
    } finally {
      setBusy(false);
    }
  };
  return (
    <>
      <PageTitle eyebrow="SITE REGISTER" title="Mining sites" description="Register a site for research. Creating a site does not assert an official mine location or permission." />
      <div className="split-layout">
        <section className="panel">
          <div className="panel-heading"><div><h2>Register a site</h2><p>Administrative region and source can be linked after verified records are imported.</p></div></div>
          <form className="form-stack" onSubmit={create}>
            <label>Site name<input required value={name} onChange={(event) => setName(event.target.value)} maxLength={240} placeholder="Enter a documented site name" /></label>
            <label>Commodity <span className="optional">Optional</span><input value={commodity} onChange={(event) => setCommodity(event.target.value)} maxLength={120} placeholder="e.g. iron ore" /></label>
            <button className="button button-primary" disabled={busy}>{busy ? "Saving…" : "Create unverified site record"}</button>
            {message && <div className={message.includes("created") ? "success-message" : "inline-warning"}>{message}</div>}
          </form>
        </section>
        <section className="panel">
          <div className="panel-heading"><div><h2>Registered sites</h2><p>Records currently stored in the database.</p></div><button className="text-button" onClick={() => void reload()}>Refresh</button></div>
          {error ? <ErrorBanner message={error} onRetry={() => void reload()} /> : loading ? <p className="muted">Loading sites…</p> : sites?.length ? <div className="record-list">{sites.map((site) => <div className="record-row" key={site.id}><div><strong>{site.name}</strong><p>{site.commodity || "Commodity not recorded"} · {site.record_status}</p></div><span className="status-pill unverified">Unverified</span></div>)}</div> : <EmptyState title="No sites registered" description="No mining locations are supplied by default. Add only a site supported by a source you can cite." />}
        </section>
      </div>
    </>
  );
}

function BoundariesPage() {
  const { data: sites, error: siteError } = useResource<Site[]>(api.sites);
  const [siteId, setSiteId] = useState("");
  const [sourceReference, setSourceReference] = useState("");
  const [validFrom, setValidFrom] = useState("");
  const [validTo, setValidTo] = useState("");
  const [geometry, setGeometry] = useState<GeoJSON.Polygon | null>(null);
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const { data: boundaries, reload } = useResource<BoundaryRecord[]>(api.boundaries);
  const siteBoundaries = boundaries?.filter((item) => !siteId || item.site_id === siteId) ?? [];

  const saveManual = async () => {
    if (!siteId || !geometry) {
      setMessage("Select a site and draw a polygon with at least three vertices.");
      return;
    }
    setBusy(true);
    setMessage("");
    try {
      await api.saveManualBoundary({
        site_id: siteId,
        geometry,
        valid_from: validFrom || null,
        valid_to: validTo || null,
        source_reference: sourceReference || null,
      });
      setGeometry(null);
      setMessage("Boundary version saved as unverified. It is not treated as an official lease boundary.");
      await reload();
    } catch (reason) {
      setMessage(reason instanceof Error ? reason.message : "Boundary could not be saved");
    } finally {
      setBusy(false);
    }
  };

  const importFile = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const form = event.currentTarget;
    const data = new FormData(form);
    if (!siteId) {
      setMessage("Select a mining site before importing a boundary.");
      return;
    }
    data.set("site_id", siteId);
    data.set("source_reference", sourceReference);
    if (validFrom) data.set("valid_from", validFrom);
    if (validTo) data.set("valid_to", validTo);
    setBusy(true);
    setMessage("");
    try {
      await api.importBoundary(data);
      setMessage("Boundary imported and saved as unverified. Review the source before assigning official status.");
      await reload();
      form.reset();
    } catch (reason) {
      setMessage(reason instanceof Error ? reason.message : "Boundary import failed");
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
      <PageTitle eyebrow="BOUNDARY RECORDS" title="Mining boundary management" description="Import a sourced file or digitize a draft polygon. New geometry is always unverified until documented review." />
      {siteError && <ErrorBanner message={siteError} />}
      {!sites?.length && <div className="notice-box">Create a site record before adding a boundary. No sites or lease polygons are preloaded.</div>}
      <div className="panel boundary-controls">
        <div className="form-grid">
          <label>Mining site<select value={siteId} onChange={(event) => setSiteId(event.target.value)}><option value="">Select a registered site</option>{sites?.map((site) => <option value={site.id} key={site.id}>{site.name}</option>)}</select></label>
          <label>Valid from<input type="date" value={validFrom} onChange={(event) => setValidFrom(event.target.value)} /></label>
          <label>Valid to<input type="date" value={validTo} onChange={(event) => setValidTo(event.target.value)} /></label>
          <label className="wide-field">Source document/reference<input value={sourceReference} onChange={(event) => setSourceReference(event.target.value)} placeholder="Issuing authority, record ID or URL" /></label>
        </div>
      </div>
      <div className="content-grid boundary-grid">
        <section className="panel">
          <div className="panel-heading"><div><h2>Interactive digitization</h2><p>Click to add vertices; drag points to edit the draft.</p></div></div>
          <InteractiveMap onPolygonReady={setGeometry} />
          <div className="form-actions"><span className="muted">{geometry ? "Draft polygon ready to save." : "No geometry selected."}</span><button className="button button-primary" disabled={busy || !geometry || !siteId} onClick={() => void saveManual()}>{busy ? "Saving…" : "Save unverified version"}</button></div>
          {geometry && <p className="small-note">The digitized geometry is a user-provided draft and must not be interpreted as an official boundary.</p>}
        </section>
        <section className="panel">
          <div className="panel-heading"><div><h2>Official file import</h2><p>Accepted formats: GeoJSON, GeoPackage, or zipped Shapefile.</p></div></div>
          <form className="form-stack" onSubmit={(event) => void importFile(event)}>
            <label>Boundary file<input type="file" name="file" accept=".json,.geojson,.gpkg,.zip" required /></label>
            <label>GeoPackage layer <span className="optional">Optional</span><input name="layer" placeholder="Layer name, if needed" /></label>
            <button className="button button-secondary" disabled={busy || !siteId}>{busy ? "Importing…" : "Validate and import"}</button>
          </form>
          {message && <div className={message.includes("saved") || message.includes("imported") ? "success-message" : "inline-warning"}>{message}</div>}
          <div className="divider" />
          <h3>Stored boundary versions</h3>
          {siteBoundaries.length ? <div className="record-list">{siteBoundaries.map((boundary) => <div className="record-row" key={boundary.id}><div><strong>{boundary.source_type.replaceAll("_", " ")}</strong><p>{(boundary.area_m2 / 10000).toFixed(2)} ha · {boundary.valid_from || "start unknown"} to {boundary.valid_to || "expiry unknown"}</p></div><span className="status-pill unverified">{boundary.verification_status}</span></div>)}</div> : <EmptyState title="No boundary versions" description="Validated imports and digitized drafts will be listed here with their verification state." />}
        </section>
      </div>
    </>
  );
}

function PermissionsPage() {
  const { data: sites } = useResource<Site[]>(api.sites);
  const { data: permissions, error, reload } = useResource<Permission[]>(api.permissions);
  const [siteId, setSiteId] = useState("");
  const [instrumentType, setInstrumentType] = useState("");
  const [reference, setReference] = useState("");
  const [authority, setAuthority] = useState("");
  const [boundaryVersionId, setBoundaryVersionId] = useState("");
  const [parametersText, setParametersText] = useState("{}");
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const { data: boundaryVersions } = useResource<BoundaryRecord[]>(api.boundaries);

  useEffect(() => {
    setBoundaryVersionId("");
  }, [siteId]);

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setBusy(true);
    setMessage("");
    try {
      const parameters = JSON.parse(parametersText);
      if (!parameters || Array.isArray(parameters) || typeof parameters !== "object") {
        throw new Error("Operational parameters must be a JSON object.");
      }
      await api.createPermission({
        site_id: siteId,
        boundary_version_id: boundaryVersionId || null,
        instrument_type: instrumentType,
        issuing_authority: authority || null,
        instrument_reference: reference || null,
        valid_from: startDate,
        valid_to: endDate || null,
        parameters,
        source_reference: reference || null,
        verification_status: "unverified",
      });
      setMessage("Permission record saved as unverified. Source documents still require review.");
      setInstrumentType("");
      setReference("");
      await reload();
    } catch (reason) {
      setMessage(reason instanceof Error ? reason.message : "Permission record could not be saved");
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
      <PageTitle eyebrow="PERMISSION REGISTER" title="Permission management" description="Store dated source records and amendments. Record entry alone does not verify legal status." />
      <div className="split-layout">
        <section className="panel">
          <div className="panel-heading"><div><h2>Add permission record</h2><p>Each submission is stored as a new immutable record version.</p></div></div>
          {!sites?.length ? <EmptyState title="No sites available" description="Register a site before attaching permission records." /> : (
            <form className="form-stack" onSubmit={(event) => void submit(event)}>
              <label>Mining site<select required value={siteId} onChange={(event) => setSiteId(event.target.value)}><option value="">Select a site</option>{sites.map((site) => <option key={site.id} value={site.id}>{site.name}</option>)}</select></label>
              <label>Instrument type<input required value={instrumentType} onChange={(event) => setInstrumentType(event.target.value)} placeholder="Environmental clearance, lease, etc." /></label>
              <label>Issuing authority<input value={authority} onChange={(event) => setAuthority(event.target.value)} /></label>
              <label>Instrument reference / source<input value={reference} onChange={(event) => setReference(event.target.value)} placeholder="Official reference or source URL" /></label>
              <label>Associated boundary version <span className="optional">Optional; remains unverified until reviewed</span><select value={boundaryVersionId} onChange={(event) => setBoundaryVersionId(event.target.value)}><option value="">No boundary linked</option>{boundaryVersions?.filter((item) => item.site_id === siteId).map((item) => <option key={item.id} value={item.id}>{item.source_type.replaceAll("_", " ")} · {item.id.slice(0, 8)} · {item.verification_status}</option>)}</select></label>
              <label>Operational parameters <span className="optional">JSON object from the source record</span><textarea rows={4} value={parametersText} onChange={(event) => setParametersText(event.target.value)} /></label>
              <div className="form-grid"><label>Valid from<input required type="date" value={startDate} onChange={(event) => setStartDate(event.target.value)} /></label><label>Valid to<input type="date" value={endDate} onChange={(event) => setEndDate(event.target.value)} /></label></div>
              <button className="button button-primary" disabled={busy}>{busy ? "Saving…" : "Save unverified record"}</button>
              {message && <div className={message.includes("saved") ? "success-message" : "inline-warning"}>{message}</div>}
            </form>
          )}
        </section>
        <section className="panel">
          <div className="panel-heading"><div><h2>Permission history</h2><p>Validity periods and verification status are shown separately.</p></div></div>
          {error ? <ErrorBanner message={error} onRetry={() => void reload()} /> : permissions?.length ? <div className="record-list">{permissions.map((item) => <div className="record-row" key={item.id}><div><strong>{item.instrument_type}</strong><p>{item.valid_from} — {item.valid_to || "no recorded expiry"} · {item.instrument_reference || "reference not provided"}</p></div><span className="status-pill unverified">{item.verification_status}</span></div>)}</div> : <EmptyState title="No permission records" description="No permissions are fabricated or preloaded. Add source-linked records for a registered site." />}
        </section>
      </div>
    </>
  );
}

function MonitoringPage() {
  const { data, error, loading, reload } = useResource<Array<Record<string, unknown>>>(api.results);
  return (
    <>
      <PageTitle eyebrow="SATELLITE ANALYSIS" title="Satellite monitoring" description="Sentinel-1, Sentinel-2 and fused processing interfaces are being prepared; no detection jobs are executed yet." />
      {error && <ErrorBanner message={error} onRetry={() => void reload()} />}
      <div className="metric-grid three">
        <div className="metric-card"><span className="metric-label">Sentinel-1</span><strong>Ready for catalog</strong><span className="metric-note">No observation ingestion configured</span></div>
        <div className="metric-card"><span className="metric-label">Sentinel-2</span><strong>Ready for catalog</strong><span className="metric-note">No observation ingestion configured</span></div>
        <div className="metric-card"><span className="metric-label">Sensor fusion</span><strong>Not run</strong><span className="metric-note">No processing outputs</span></div>
      </div>
      <section className="panel"><div className="panel-heading"><div><h2>Disturbance candidates</h2><p>Candidate outputs will include sensor, observation interval, method and quality flags.</p></div></div>{loading ? <p className="muted">Loading results…</p> : data?.length ? <div className="record-list">{data.map((row) => <pre className="result-json" key={String(row.id)}>{JSON.stringify(row, null, 2)}</pre>)}</div> : <EmptyState title="No monitoring results" description="No satellite processing has been run. This empty state is intentional; no synthetic imagery or results are supplied." />}</section>
    </>
  );
}

function AnalyticsPage() {
  const { data, error, loading, reload } = useResource<Record<string, unknown>>(
    () => fetch(`${import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000/api/v1"}/analytics/summary`).then(async (response) => {
      if (!response.ok) throw new Error(`Analytics request failed (${response.status})`);
      return response.json() as Promise<Record<string, unknown>>;
    }),
  );
  const { data: annual, error: annualError, loading: annualLoading, reload: reloadAnnual } =
    useResource<Array<{ year: number; candidate_count: number }>>(api.annualMetrics);
  return (
    <>
      <PageTitle eyebrow="PERFORMANCE AND TRENDS" title="Analytics" description="Metrics are shown only when backed by stored outputs and a defined validation protocol." />
      {error && <ErrorBanner message={error} onRetry={() => void reload()} />}
      {annualError && <ErrorBanner message={annualError} onRetry={() => void reloadAnnual()} />}
      <div className="metric-grid three">
        <div className="metric-card"><span className="metric-label">Disturbance candidates</span><strong>{loading ? "—" : String(data?.candidate_count ?? 0)}</strong><span className="metric-note">Stored records</span></div>
        <div className="metric-card"><span className="metric-label">Year-wise analysis</span><strong>Not available</strong><span className="metric-note">No annual results</span></div>
        <div className="metric-card"><span className="metric-label">Validation metrics</span><strong>Not evaluated</strong><span className="metric-note">Independent reference data required</span></div>
      </div>
      <section className="panel"><div className="panel-heading"><div><h2>Annual disturbance candidate records</h2><p>Counts are grouped by recorded candidate start year; they are not area estimates or legal findings.</p></div></div>{annualLoading ? <p className="muted">Loading annual records…</p> : annual?.length ? <div className="chart-wrap"><ResponsiveContainer width="100%" height="100%"><BarChart data={annual} margin={{ top: 8, right: 12, left: 0, bottom: 4 }}><CartesianGrid stroke="#edf1f4" vertical={false} /><XAxis dataKey="year" tick={{ fontSize: 10 }} /><YAxis allowDecimals={false} tick={{ fontSize: 10 }} /><Tooltip /><Bar dataKey="candidate_count" name="Candidate records" fill="#14866e" radius={[4, 4, 0, 0]} /></BarChart></ResponsiveContainer></div> : <EmptyState title="No evaluation series" description="No year-tagged candidate records or accuracy scores exist. Satellite-1/2 comparison requires comparable runs and independent validation." />}</section>
    </>
  );
}

function DiagnosticsPage() {
  const { data: sites } = useResource<Site[]>(api.sites);
  const { data: providerDiagnostics, error: providerError } = useResource<Record<string, unknown>>(api.diagnostics);
  const { data: coverage, error: coverageError, loading: coverageLoading, reload: reloadCoverage } =
    useResource<CoverageSummary>(api.coverageSummary);
  const [siteId, setSiteId] = useState("");
  const [screeningCandidateId, setScreeningCandidateId] = useState("");
  const [coverageYear, setCoverageYear] = useState("2024");
  const [availability, setAvailability] = useState<Record<string, unknown> | null>(null);
  const [error, setError] = useState("");
  const candidateIds = Object.keys(coverage?.candidates ?? {});
  const activeCandidateId = candidateIds.includes(screeningCandidateId)
    ? screeningCandidateId
    : candidateIds[0] ?? "";
  const candidate = activeCandidateId ? coverage?.candidates[activeCandidateId] : undefined;
  const availableYears = Object.keys(candidate?.sensors.sentinel1?.years ?? {}).sort();
  const selectedYear = availableYears.includes(coverageYear)
    ? coverageYear
    : availableYears[availableYears.length - 1] ?? "";
  const annualCoverage = availableYears.map((year) => ({
    year,
    sentinel1: candidate?.sensors.sentinel1?.years[year]?.valid_observations ?? null,
    sentinel2: candidate?.sensors.sentinel2?.years[year]?.valid_observations ?? null,
    landsat: candidate?.sensors.landsat?.years[year]?.valid_observations ?? null,
  }));
  const monthlyCoverage = Array.from({ length: 12 }, (_, index) => {
    const month = String(index + 1);
    return {
      month: new Date(2000, index).toLocaleString("en", { month: "short" }),
      sentinel1: candidate?.sensors.sentinel1?.years[selectedYear]?.monthly_valid[month] ?? 0,
      sentinel2: candidate?.sensors.sentinel2?.years[selectedYear]?.monthly_valid[month] ?? 0,
      landsat: candidate?.sensors.landsat?.years[selectedYear]?.monthly_valid[month] ?? 0,
    };
  });
  const qualityRows = ["sentinel1", "sentinel2", "landsat"].map((sensor) => {
    const yearly = candidate?.sensors[sensor]?.years ?? {};
    const rejected = Object.values(yearly).reduce<Record<string, number>>((totals, year) => {
      for (const [reason, count] of Object.entries(year.quality_rejections)) {
        totals[reason] = (totals[reason] ?? 0) + count;
      }
      return totals;
    }, {});
    return { sensor, rejected: Object.entries(rejected).sort(([a], [b]) => a.localeCompare(b)) };
  });
  const check = async () => {
    if (!siteId) return;
    setError("");
    try {
      setAvailability(await api.availability(siteId));
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Availability check failed");
    }
  };
  useEffect(() => { if (siteId) void check(); }, [siteId]);
  return (
    <>
      <PageTitle eyebrow="CATALOG AND JOB HEALTH" title="Data availability diagnostics" description="Distinguish archive coverage from usable observations and processing status." />
      <section className="panel">
        <div className="form-grid"><label>Mining site<select value={siteId} onChange={(event) => setSiteId(event.target.value)}><option value="">Select a site</option>{sites?.map((site) => <option key={site.id} value={site.id}>{site.name}</option>)}</select></label><div className="form-align"><button className="button button-primary" disabled={!siteId} onClick={() => void check()}>Check catalog</button></div></div>
        {error && <ErrorBanner message={error} />}
        {availability ? <div className="diagnostic-result"><div><span className="eyebrow">CURRENT STATUS</span><h2>{String(availability.status).replaceAll("_", " ")}</h2></div><dl><dt>Catalogued observations</dt><dd>{String(availability.catalogued_observation_count ?? "Unknown")}</dd><dt>Valid observations</dt><dd>{String(availability.valid_observation_count ?? "Not computed")}</dd><dt>Period</dt><dd>{String(availability.period ?? "Not queried")}</dd><dt>Note</dt><dd>{String(availability.note ?? "")}</dd></dl></div> : !sites?.length ? <EmptyState title="No sites available" description="Register a site before requesting a site-specific catalog diagnostic." /> : <p className="muted">Select a site to inspect catalog status.</p>}
      </section>
      <section className="panel"><div className="panel-heading"><div><h2>Provider configuration</h2><p>Configuration state only; no credentials are exposed.</p></div></div>{providerError ? <ErrorBanner message={providerError} /> : <pre className="result-json">{JSON.stringify(providerDiagnostics, null, 2)}</pre>}<EmptyState title="No items ingested into MineWatch" description="The coverage report below reads public STAC metadata directly; satellite observations are not downloaded or stored in MineWatch." /></section>
      <section className="panel">
        <div className="panel-heading">
          <div>
            <h2>Public archive coverage</h2>
            <p>STAC scene counts are metadata diagnostics, not pixel-validated coverage.</p>
          </div>
          {coverage && <button className="text-button" onClick={() => void reloadCoverage()}>Refresh report</button>}
        </div>
        {coverageLoading ? <p className="muted">Loading catalog coverage report…</p> : coverageError ? (
          <ErrorBanner message={coverageError} onRetry={() => void reloadCoverage()} />
        ) : !coverage || !candidate ? (
          <EmptyState title="No coverage report" description="Run the STAC coverage diagnostic to populate charts from actual public catalog metadata." />
        ) : (
          <>
            <div className="notice-box">{coverage.coverage_scope} Report generated {new Date(coverage.generated_at_utc).toLocaleString()}.</div>
            <div className="form-grid coverage-selectors">
              <label>Candidate screening area
                <select value={activeCandidateId} onChange={(event) => setScreeningCandidateId(event.target.value)}>
                  {candidateIds.map((id) => <option value={id} key={id}>{coverage.candidates[id].name}</option>)}
                </select>
              </label>
              <label>Monthly chart year
                <select value={selectedYear} onChange={(event) => setCoverageYear(event.target.value)}>
                  {availableYears.map((year) => <option value={year} key={year}>{year}</option>)}
                </select>
              </label>
            </div>
            <p className="small-note">Administrative screening districts: {candidate.screening_districts.join("; ")}. These are not mine locations or permission boundaries. “Valid” means required catalog assets/metadata passed the configured screen; no raster pixels were downloaded or masked.</p>
            <div className="content-grid">
              <div>
                <h3>Annual metadata-screened scenes</h3>
                <div className="chart-wrap">
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={annualCoverage}>
                      <CartesianGrid stroke="#edf1f4" vertical={false} />
                      <XAxis dataKey="year" tick={{ fontSize: 10 }} />
                      <YAxis allowDecimals={false} tick={{ fontSize: 10 }} />
                      <Tooltip />
                      <Legend />
                      <Line type="monotone" dataKey="sentinel1" name="Sentinel-1" stroke="#146b8c" connectNulls={false} />
                      <Line type="monotone" dataKey="sentinel2" name="Sentinel-2" stroke="#14866e" connectNulls={false} />
                      <Line type="monotone" dataKey="landsat" name="Landsat 8/9" stroke="#c8781c" connectNulls={false} />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              </div>
              <div>
                <h3>Monthly metadata-screened scenes · {selectedYear}</h3>
                <div className="chart-wrap">
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={monthlyCoverage}>
                      <CartesianGrid stroke="#edf1f4" vertical={false} />
                      <XAxis dataKey="month" tick={{ fontSize: 10 }} />
                      <YAxis allowDecimals={false} tick={{ fontSize: 10 }} />
                      <Tooltip />
                      <Legend />
                      <Line type="monotone" dataKey="sentinel1" name="Sentinel-1" stroke="#146b8c" />
                      <Line type="monotone" dataKey="sentinel2" name="Sentinel-2" stroke="#14866e" />
                      <Line type="monotone" dataKey="landsat" name="Landsat 8/9" stroke="#c8781c" />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              </div>
            </div>
            <div className="record-list">
              {["sentinel1", "sentinel2", "landsat"].map((sensor) => {
                const year = candidate.sensors[sensor]?.years[selectedYear];
                const missingMonths = year?.missing_months ?? [];
                return (
                  <div className="record-row" key={sensor}>
                    <div>
                      <strong>{sensor === "sentinel1" ? "Sentinel-1 GRD" : sensor === "sentinel2" ? "Sentinel-2 L2A" : "Landsat 8/9 C2 L2"}</strong>
                      <p>
                        {year?.status === "queried"
                          ? `${year.total_observations} catalog items; ${year.valid_observations} passed metadata screen; ${year.valid_acquisition_days ?? "unknown"} valid acquisition days; median scene cloud ${year.median_cloud_cover_pct ?? "not reported"}%; ${year.catalog_footprint_union_pct ?? "unknown"}% catalog footprint union`
                          : year?.status ?? "No data"}
                      </p>
                    </div>
                    <span className="status-pill">{missingMonths.length ? `Missing months: ${missingMonths.join(", ")}` : "No missing months in metadata screen"}</span>
                  </div>
                );
              })}
            </div>
            <h3>Quality screen rejections · 2019–2024</h3>
            <div className="record-list">
              {qualityRows.map(({ sensor, rejected }) => (
                <div className="record-row" key={sensor}>
                  <strong>{sensor}</strong>
                  <span>{rejected.length ? rejected.map(([reason, count]) => `${reason}: ${count}`).join(" · ") : "No metadata-screen rejections recorded"}</span>
                </div>
              ))}
            </div>
            <div className="small-note">Scene cloud percentage is a tile-level metadata statistic, not a cloud/shadow mask. Optical “valid” counts are not clear-pixel counts. Footprint union uses catalog geometries and can overstate clear-data coverage.</div>
          </>
        )}
      </section>
    </>
  );
}

function ReportsPage() {
  const { data, error, loading, reload } = useResource<Array<Record<string, unknown>>>(api.reports);
  return (
    <>
      <PageTitle eyebrow="EXPORTS" title="Reports" description="Reports will include source references, processing versions, validation status and uncertainty." />
      {error && <ErrorBanner message={error} onRetry={() => void reload()} />}
      {loading ? <p className="muted">Loading reports…</p> : data?.length ? <div className="panel"><div className="record-list">{data.map((report) => <pre className="result-json" key={String(report.id)}>{JSON.stringify(report, null, 2)}</pre>)}</div></div> : <section className="panel"><EmptyState title="No reports generated" description="Report generation remains disabled until processing workers are configured." /></section>}
    </>
  );
}

function EmptyState({ title, description }: { title: string; description: string }) {
  return <div className="empty-state"><div className="empty-icon">—</div><strong>{title}</strong><p>{description}</p></div>;
}

function ErrorBanner({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return <div className="error-banner"><span>{message}</span>{onRetry && <button className="text-button" onClick={onRetry}>Retry</button>}</div>;
}

export default App;
