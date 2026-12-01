# MineWatch System Architecture

**Status:** Design proposal — not implemented or tested  
**Scope:** Architecture and technical design only  
**Geographic focus:** India  
**Research constraint:** Satellite-derived disturbance is evidence of observed surface change, not proof of unauthorized or illegal mining.

## 1. Architecture principles and decisions

MineWatch is a research and geospatial assessment platform for monitoring surface disturbance in selected open-pit mining areas. It is designed to expand from a site pilot to multiple Indian states and districts without assuming that national mining boundaries or permission histories are already available.

The architecture follows these principles:

1. **Scientific evidence and legal records remain distinct.** A disturbance candidate is a remote-sensing result. A boundary and permission assessment is a separate, provenance-linked comparison. The system never converts a satellite result directly into a legal conclusion.
2. **Historical records are immutable.** Boundary and permission changes create new versions. Corrections are auditable; prior versions are not overwritten.
3. **Provenance is first-class.** Inputs, source documents, processing parameters, software versions, outputs and validation runs are linked.
4. **Heavy processing is asynchronous.** API requests validate and enqueue work; worker processes perform geospatial computation.
5. **Raster data do not belong in the relational database.** PostGIS holds spatial metadata and analysis vectors; cloud-optimized raster outputs and source documents live in object storage.
6. **Sensor experiments remain independently reproducible.** Sentinel-1-only, Sentinel-2-only and fused outputs are separate products with explicit configuration and algorithm versions.
7. **Begin with a modular monolith and worker pool, not microservices.** This reduces operational complexity while preserving module boundaries that can later be separated if measured load requires it.
8. **No fabricated coverage, labels or results.** Missing observations, unverified boundaries and unevaluated metrics are represented as missing/unknown, not as zero or successful values.

### Proposed high-level choices

- **Frontend:** React + TypeScript, MapLibre GL JS, Recharts.
- **API:** Python + FastAPI + Pydantic, versioned REST API and OpenAPI specification.
- **Database:** PostgreSQL + PostGIS.
- **Processing:** Google Earth Engine (GEE) behind a provider adapter where project terms and processing needs permit; Python geospatial libraries for local processing, verification and reproducible post-processing.
- **Raster/vector files:** Object storage with Cloud Optimized GeoTIFF (COG), GeoPackage and optionally STAC metadata.
- **Background work:** Celery workers with Redis as broker for the initial design; run workers separately from the API.
- **Deployment:** Docker images and a small set of services. Consider orchestration only when operational demand justifies it.

The feasibility assessment established that Sentinel-1 and Sentinel-2 provide useful historical archives, but exact usable observation counts must be checked for each approved site and time interval. Indian clearance and lease documents are potential sources, not a confirmed national archive of authoritative historical GIS boundaries. Site onboarding therefore includes a data-readiness gate.

## 2. System architecture

```mermaid
flowchart LR
    U[Public dashboard user] --> FE[React and TypeScript frontend]
    O[Authorized data operator] --> FE
    FE -->|HTTPS REST and GeoJSON| API[FastAPI API]
    API --> AUTHZ[Policy boundary for future authorization]
    API --> PG[(PostgreSQL and PostGIS)]
    API --> OBJ[(Object storage: source files, COGs, reports)]
    API --> Q[Redis task broker]
    Q --> W[Celery worker pool]
    W --> GEE[Earth Engine provider adapter]
    W --> EO[Python geospatial processing]
    EO --> PG
    EO --> OBJ
    GEE --> EO
    API --> TILES[Vector/raster tile service]
    TILES --> FE
    API --> OBS[Logs, job events and provenance]
    W --> OBS
    PG --> API
    OBJ --> API
```

The diagram shows logical components, not deployed services. GEE, tile serving, and object storage can be external or self-hosted choices. The dashboard should open directly without a login page. Public read-only access is compatible with that requirement. Write operations—boundary imports, digitization, permission edits and job submission—must not be left anonymously writable in a production deployment. An initial deployment can restrict these functions at the network/service boundary; authentication is deliberately not implemented in this design phase.

## 3. Frontend and user experience

### 3.1 Navigation and pages

The dashboard opens at **National Overview**, with navigation from national to state, district and site context. Every screen distinguishes:

- **Observed candidate:** algorithmically detected surface change, with sensor, period, method and confidence/quality metadata.
- **Verified record:** a permission, boundary, source document or reference label with verification status and provenance.
- **Assessment flag:** a possible spatial or temporal inconsistency requiring review; not a legal determination.

| Interface | Main user task | Backend communication |
|---|---|---|
| **National Dashboard** | Show monitoring coverage, actual processing status, candidate summaries and data gaps. | `GET /overview`, `GET /regions`, paged site/statistics endpoints. Values are computed from persisted records; unknown coverage is shown as unknown. |
| **State and District Explorer** | Filter sites, observations and results by administrative unit. | `GET /regions?level=state|district`, `GET /sites?state_id=&district_id=`. |
| **Mining Site Explorer** | View mine metadata, boundary/permission history, processing runs and candidate history. | `GET /sites/{id}`, `/boundaries`, `/permissions`, `/jobs`, `/results`. |
| **Interactive Satellite Map** | View administrative regions, site boundaries, observations, candidate layers and time comparisons. | Site/region APIs and map-tile endpoints; use GeoJSON only for small/limited features and tiles for large national layers. |
| **Mining Boundary Management** | Import official geometry or submit a manually digitized boundary for review. | Import/validation endpoints and immutable boundary-version endpoints. |
| **Permission Management** | Record permission instruments, periods, parameters and source documents. | Permission record/version endpoints; document metadata and secure object links. |
| **Year-wise Analysis** | Compare annual or seasonal products and summaries. | Results and statistics filtered by time window, algorithm version and sensor. |
| **Sensor Comparison** | Compare S1-only, S2-only and fused runs on the same AOI/period. | Processing-run and evaluation endpoints; enforce common comparison keys. |
| **Data Availability Diagnostics** | Inspect acquisitions, usable pixels, gaps, cloud conditions and failed jobs. | Observation inventory and diagnostics endpoints, with explicit denominator and masking criteria. |
| **Reports and Analytics** | Export a sourced, reproducible report. | Report-job endpoint; completed output returned from object storage with provenance metadata. |

### 3.2 Frontend-backend interaction

```mermaid
sequenceDiagram
    actor User
    participant UI as React UI
    participant API as FastAPI
    participant DB as PostGIS
    participant Queue as Task broker
    participant Worker
    participant Store as Object storage

    User->>UI: Open dashboard or select a site
    UI->>API: GET overview/site/availability
    API->>DB: Read scoped metadata and geometries
    DB-->>API: Results and provenance references
    API-->>UI: JSON or GeoJSON response
    UI->>API: POST analysis request
    API->>DB: Create job and input snapshot
    API->>Queue: Enqueue job ID
    API-->>UI: 202 Accepted and job ID
    Queue->>Worker: Deliver job
    Worker->>Store: Write COGs and report artifacts
    Worker->>DB: Persist outputs, metrics and job state
    UI->>API: GET job status/results
    API-->>UI: Status, result references and provenance
```

All list endpoints need pagination and explicit filters. Map requests should be bounded by region, zoom, date and layer. The UI should not request country-wide raw geometries or raster pixels in a single JSON response.

## 4. Backend module design and API responsibilities

Modules are logical packages in one FastAPI application and worker codebase. They communicate through typed service interfaces and persisted job/artifact references, not direct cross-module database writes where avoidable.

| Backend module | Responsibility |
|---|---|
| Geographic regions | Store and query state/district hierarchies and authoritative administrative-boundary provenance. |
| Mining sites | Manage site identity, commodity, operator/source metadata, administrative associations and lifecycle. |
| Boundary management | Validate imports/digitization, record geometry versions, verification state, source and uncertainty. |
| Permission management | Record permission instruments, validity periods, amendments, conditions and document provenance. |
| Satellite data ingestion | Discover/catalog observations and derived products; maintain spatial/temporal coverage, cloud/quality metrics and gaps. |
| Sentinel-1 processing | Filter compatible acquisitions and produce SAR indicators and change products. |
| Sentinel-2 processing | Apply cloud/shadow masking, surface-reflectance preparation and spectral indicators. |
| Sensor fusion | Combine compatible sensor features/products, preserving each source contribution and missing-data mask. |
| Temporal change detection | Generate per-period candidate layers and trajectories using versioned configurations. |
| Terrain analysis | Derive terrain context from DEM and support SAR/geometric interpretation; not infer current mine volumes from an old DEM. |
| Spatial permission assessment | Compare dated candidates against the appropriate verified permission/boundary version and report spatial inconsistencies. |
| Validation and evaluation | Manage reference samples, splits, confusion matrices and evaluation runs. |
| Reporting and analytics | Aggregate persisted outputs and generate reports with methods and provenance. |
| Job orchestration | Enqueue work, track state, retries, cancellation and output artifacts. |

### 4.1 API module specification

Base path: `/api/v1`. Pydantic request/response models should validate identifiers, date ranges, enums and geometry payload size. A request accepted for heavy work returns `202 Accepted` and a job identifier; it does not block until raster processing completes.

| Resource | Example routes | Responsibility |
|---|---|---|
| Overview/analytics | `GET /overview`, `GET /analytics/summary` | Return aggregates with filters, provenance/definition metadata and explicit data-availability state. |
| Regions | `GET /regions`, `GET /regions/{id}`, `GET /regions/{id}/children` | Navigate India/state/district records and return boundaries or tile references. |
| Sites | `GET /sites`, `POST /sites`, `GET /sites/{id}`, `PATCH /sites/{id}` | Query/create site metadata. Edits are audited; no boundary geometry overwrite through generic site patch. |
| Boundaries | `GET /sites/{id}/boundaries`, `POST /boundary-imports`, `POST /sites/{id}/boundary-versions`, `POST /boundary-versions/{id}/verification` | Import, validate and version official or manually digitized geometry. |
| Permissions | `GET /sites/{id}/permissions`, `POST /permissions`, `POST /permissions/{id}/versions` | Store instruments, valid periods, amended terms and source-document references. |
| Observations | `GET /observations`, `GET /sites/{id}/availability` | Return acquisitions, coverage/quality information and gaps by sensor/time. |
| Jobs | `POST /jobs`, `GET /jobs`, `GET /jobs/{id}`, `POST /jobs/{id}/cancel` | Submit diagnostics, processing, evaluation or report tasks and inspect lifecycle. |
| Results | `GET /sites/{id}/results`, `GET /results/{id}`, `GET /results/{id}/tiles` | Return persisted candidate metadata, statistics and raster/vector tile references. |
| Assessment | `POST /sites/{id}/permission-assessments`, `GET /assessments/{id}` | Run a time-aware comparison against selected verified record versions. |
| Validation | `POST /validation-samples/imports`, `GET /evaluations`, `POST /evaluations` | Manage reference evidence and reproducible evaluation runs. |
| Reports | `POST /reports`, `GET /reports/{id}` | Generate and retrieve methods/provenance-aware reports asynchronously. |

### 4.2 Error and job semantics

Use explicit validation errors for malformed geometries, unsupported CRS, invalid dates and missing required provenance. A failed provider query, export or processing stage must yield a failed or partially failed job with an error code/message and stage—not a success-shaped empty result. Retries must be idempotent. Persist job events for state transitions.

## 5. Satellite processing architecture

### 5.1 Processing provider strategy

Use a provider abstraction so the scientific workflow is not coupled to one platform:

- **GEE:** Useful for broad archive access, collection filtering and scalable compositing. Its availability, quotas, task behavior, terms and asset/export constraints must be reviewed for the project’s intended use. The exact site inventory still requires a catalog query.
- **Local Python:** Rasterio, GeoPandas, NumPy and Pandas support inspection, local reprojection/masking, reproducible post-processing and independent verification. Local compute/storage requirements increase with national-scale archives.
- **Recommended hybrid:** Use a provider adapter for archive discovery/processing. Persist source identifiers, filters, dates, collection version and configuration. Export durable outputs to project-controlled object storage and validate them locally. Avoid relying on undocumented UI state or ephemeral computation.

Use one immutable processing configuration per run: site/AOI version, period, sensor, product collection, preprocessing parameters, algorithm/version, code/container version, random seed where relevant and output identifiers. Reprocessing creates a new run; it does not replace an older result.

### 5.2 Sensor-specific workflows

```mermaid
flowchart TD
    A[Approved site and analysis period] --> B[Observation inventory and data-readiness check]
    B --> C{Requested experiment}
    C -->|Sentinel-1 only| S1A[Filter GRD scenes by time, footprint, orbit and polarization]
    S1A --> S1B[Check acquisition consistency and coverage]
    S1B --> S1C[Speckle/terrain-aware processing as configured]
    S1C --> S1D[Backscatter and temporal-change features]
    C -->|Sentinel-2 only| S2A[Filter Level-2A surface-reflectance scenes]
    S2A --> S2B[Cloud, cirrus, shadow and invalid-pixel mask]
    S2B --> S2C[Seasonal compositing and spectral features]
    S2C --> S2D[Optical change features]
    C -->|Fused| F1[Run compatible S1 and S2 branches independently]
    S1D --> F1
    S2D --> F1
    F1 --> F2[Align grid, dates/windows and valid-data masks]
    F2 --> F3[Feature- or decision-level fusion]
    S1D --> T[Temporal candidate generation]
    S2D --> T
    F3 --> T
    T --> Q[Quality flags and uncertainty metadata]
    Q --> R[Versioned candidate raster/vector outputs]
```

### 5.3 Processing stages

1. **Readiness and inventory:** Identify all acquisitions for the AOI and requested time window. Report missing seasons, cloud-free coverage, S1 polarization/orbit distribution, invalid pixels and product availability. Stop or mark incomplete when the requested comparison is not supportable.
2. **Spatial preparation:** Check geometry, choose an appropriate projected CRS for local distance/area operations, define a documented target grid and preserve native resolution information. Resampling choices must be recorded; do not imply that resampling increases native information.
3. **Sentinel-2:** Use surface reflectance when available; apply cloud, cloud-shadow, cirrus and invalid-data masks; compose comparable seasonal windows. Candidate features may include reflectance bands, NDVI/vegetation metrics, bare-soil indices and SWIR-based moisture/burn/soil contrast features. Index definitions and thresholds must be fixed in a versioned configuration, not assumed universal.
4. **Sentinel-1:** Filter to compatible GRD acquisitions (e.g. polarization and orbit direction), use calibrated/terrain-corrected data where appropriate, and compare like acquisition geometry. Features may include VV, VH, VV/VH or log-ratio change, and temporal statistics. Use masks/quality flags for layover, shadow, edge effects and incomplete coverage where available.
5. **DEM/terrain:** Use a declared DEM version to derive slope, aspect, elevation and terrain context. Use terrain correction appropriate to the SAR workflow. A static DEM supports context and geometric correction, not annual excavation-volume estimates.
6. **Temporal comparison:** Compare equivalent seasonal windows and record their exact dates. Produce both change magnitude and valid-observation counts. Do not equate missing observations with no change.
7. **Candidate generation:** Apply the selected baseline algorithm, preserve continuous scores and quality flags, then polygonize or summarize only with recorded minimum mapping units/smoothing parameters. Keep outputs sensor-specific before any fusion.
8. **Outputs:** Store COGs and derived rasters in object storage; store candidate vector metadata/geometries in PostGIS; attach STAC-like metadata or an equivalent manifest, input references and checksums.

### 5.4 Fusion workflow

```mermaid
flowchart LR
    S1[S1 calibrated and filtered features] --> AL[Align spatial grid and analysis windows]
    S2[S2 masked reflectance and spectral features] --> AL
    AL --> MASK[Create explicit per-sensor valid-data masks]
    MASK --> F{Fusion strategy}
    F -->|Feature-level| FEAT[Concatenate normalized features with sensor-validity flags]
    F -->|Decision-level| DEC[Combine independently generated sensor scores/candidates]
    FEAT --> MODEL[Simple documented classifier or rule set]
    DEC --> MODEL
    MODEL --> OUT[Fused candidate score and provenance]
    S1 --> SEPARATE[Retain S1-only result]
    S2 --> SEPARATE2[Retain S2-only result]
    OUT --> COMP[Compare on common site, period, grid and reference sample]
    SEPARATE --> COMP
    SEPARATE2 --> COMP
```

No-data in one sensor must not be encoded as zero-valued reflectance/backscatter. Feature-level fusion is permitted only with aligned time windows, consistent grids, documented scaling and missingness indicators. Decision-level fusion is easier to audit and is the safer initial baseline when observation timing differs. The comparison experiment should retain S1-only, S2-only and fused outputs for the same evaluation periods.

## 6. Database and data storage

### 6.1 Storage responsibilities

- **PostgreSQL/PostGIS:** Administrative/site geometries, immutable boundary and permission versions, observation/product metadata, job state, candidate vector summaries, validation/evaluation metadata, provenance and report records.
- **Object storage:** Original/source documents, uploaded GeoPackages/Shapefile bundles, COG outputs, large intermediate products, exports and generated reports. Keep content hashes, media type, access classification and source metadata in the database.
- **Map delivery:** Serve small/limited GeoJSON directly; use vector tiles for nationwide or dense candidate layers and COG/tile services for rasters. Tile caches are derived and disposable, not the source of truth.

### 6.2 Proposed logical schema

| Table/entity | Key fields and purpose |
|---|---|
| `states` | Stable state code, name, geometry, source, source date. |
| `districts` | Stable district code, state FK, name, geometry, source/version. Administrative revisions must be retained. |
| `mining_sites` | Site ID, name/aliases, commodity, mine type, operator/source claims, state/district links, status and provenance. |
| `boundary_versions` | Site FK, geometry, source type, verification status, valid-time period, recorded-time timestamps, declared/calculated area, CRS/source details, positional uncertainty and document links. Append-only. |
| `permission_records` | Instrument identity/type, issuing authority, site association and source/document references. |
| `permission_versions` | Permission FK, version/revision, validity period, boundary-version FK if established, structured parameters/conditions, record status, source evidence and recorded-time period. Append-only. |
| `satellite_observations` | Sensor/platform, product ID, acquisition time, footprint, orbit/polarization or cloud fields, source collection and availability/quality status. |
| `processing_jobs` | Job ID, task type, site/AOI snapshot, requested period, sensor, parameters, versions, status, timestamps, error code and output references. |
| `job_events` | Job FK, event time, stage, transition, message and retry count. |
| `disturbance_candidates` | Geometry/raster reference, observed interval, sensor/experiment, score/class, quality flags, algorithm/run FK and candidate—not legal—status. |
| `annual_statistics` | Site/period/run FK, defined metric, area/count and aggregation method, valid-observation denominator and uncertainty. |
| `validation_samples` | Reference geometry/sample ID, label, reference date, source/evidence, interpreter/reviewer and split assignment. Labels may remain unknown until reviewed. |
| `model_evaluations` | Run, dataset/split definition, year, class, confusion counts, metrics, uncertainty, sample design and evaluation code version. |
| `reports` | Report job, filters, output artifact/hash, generation time and linked data/run versions. |
| `data_provenance` | Entity/artifact references, source URI/document/hash, provider, acquisition/record date, transformation and verification assertions. |

### 6.3 Historical and spatial integrity

Use **valid time** for when a boundary/permission legally or operationally applies and **recorded time** for when MineWatch received/recorded that version. This bitemporal pattern supports questions such as “which permission version applied on the acquisition date?” and “what did the database know at the time of a past assessment?” A correction creates another recorded version and links to the superseded record.

Do not impose a universal non-overlap rule on permissions: distinct instruments may overlap legitimately. Use explicit revision/supersession relations and date validation within a specific instrument. Geometry comparisons and area calculations must use an appropriate projected CRS for the area of interest or geodesic calculations; preserve the source CRS and original geometry.

Use GiST indexes for geometries, B-tree indexes for IDs/status/date filters and BRIN indexes for large append-only time-ordered observation/event tables where query patterns justify them. Consider partitioning large result/observation tables by time only after real query volumes demonstrate need. Maintain spatial constraints and geometry validation at ingestion; do not silently repair and replace source geometry. Any repaired derivative must preserve the original and record its operation.

### 6.4 Entity relationship diagram

```mermaid
erDiagram
    STATES ||--o{ DISTRICTS : contains
    STATES ||--o{ MINING_SITES : administers
    DISTRICTS ||--o{ MINING_SITES : contains
    MINING_SITES ||--o{ BOUNDARY_VERSIONS : has
    MINING_SITES ||--o{ PERMISSION_RECORDS : associated_with
    PERMISSION_RECORDS ||--o{ PERMISSION_VERSIONS : versioned_as
    BOUNDARY_VERSIONS o|--o{ PERMISSION_VERSIONS : defines_extent_for
    SATELLITE_OBSERVATIONS ||--o{ PROCESSING_JOBS : consumed_by
    MINING_SITES ||--o{ PROCESSING_JOBS : analyzed_for
    PROCESSING_JOBS ||--o{ JOB_EVENTS : emits
    PROCESSING_JOBS ||--o{ DISTURBANCE_CANDIDATES : produces
    PROCESSING_JOBS ||--o{ ANNUAL_STATISTICS : summarizes
    PROCESSING_JOBS ||--o{ MODEL_EVALUATIONS : evaluated_by
    MINING_SITES ||--o{ VALIDATION_SAMPLES : sampled_at
    PROCESSING_JOBS ||--o{ REPORTS : generates
    DATA_PROVENANCE }o--o{ BOUNDARY_VERSIONS : documents
    DATA_PROVENANCE }o--o{ PERMISSION_VERSIONS : documents
    DATA_PROVENANCE }o--o{ SATELLITE_OBSERVATIONS : describes
    DATA_PROVENANCE }o--o{ PROCESSING_JOBS : records_inputs_for

    STATES {
        uuid id PK
        string official_code
        string name
        geometry geom
        string source_id
    }
    DISTRICTS {
        uuid id PK
        uuid state_id FK
        string official_code
        string name
        geometry geom
        string boundary_version
    }
    MINING_SITES {
        uuid id PK
        string name
        string commodity
        string mine_type
        uuid state_id FK
        uuid district_id FK
        string record_status
    }
    BOUNDARY_VERSIONS {
        uuid id PK
        uuid site_id FK
        geometry geom
        string source_type
        string verification_status
        daterange valid_time
        datetime recorded_at
        float positional_uncertainty_m
    }
    PERMISSION_RECORDS {
        uuid id PK
        uuid site_id FK
        string instrument_type
        string authority
        string instrument_reference
    }
    PERMISSION_VERSIONS {
        uuid id PK
        uuid permission_id FK
        uuid boundary_version_id FK
        daterange valid_time
        jsonb parameters
        string revision_reference
    }
    SATELLITE_OBSERVATIONS {
        uuid id PK
        string sensor
        string product_id
        datetime acquisition_time
        geometry footprint
        jsonb quality_metadata
    }
    PROCESSING_JOBS {
        uuid id PK
        uuid site_id FK
        string task_type
        string status
        daterange observation_period
        jsonb parameters
        string code_version
    }
    JOB_EVENTS {
        uuid id PK
        uuid job_id FK
        datetime event_time
        string stage
        string event_type
    }
    DISTURBANCE_CANDIDATES {
        uuid id PK
        uuid job_id FK
        geometry geom
        string candidate_class
        float score
        jsonb quality_flags
    }
    VALIDATION_SAMPLES {
        uuid id PK
        uuid site_id FK
        geometry sample_geom
        string reference_label
        date reference_date
        string split
    }
    ANNUAL_STATISTICS {
        uuid id PK
        uuid job_id FK
        int year
        string metric
        float value
    }
    MODEL_EVALUATIONS {
        uuid id PK
        uuid job_id FK
        jsonb confusion_counts
        jsonb metrics
        string evaluation_version
    }
    REPORTS {
        uuid id PK
        uuid job_id FK
        string artifact_uri
        string checksum
    }
    DATA_PROVENANCE {
        uuid id PK
        string source_uri
        string source_hash
        datetime acquired_or_recorded_at
        jsonb transformation
    }
```

## 7. Mining boundary and permission management

Boundary handling must support two workflows but retain one common versioned record model.

### 7.1 Official-data import

Accept GeoJSON, Shapefile bundles and GeoPackage. The import workflow should:

1. Store the original upload immutably with a checksum and uploader/source metadata.
2. Detect and require a declared CRS; reject unknown CRS instead of assuming longitude/latitude.
3. Validate supported geometry type, coordinate ranges, topology and feature count. Report self-intersections, empty geometries, duplicates and multipart conditions.
4. Preserve source features and attributes. If a valid derivative is needed, keep both original and derived geometry plus the repair/reprojection operation.
5. Validate site identity, authority, instrument reference, permission start/end dates, revision date and required attributes.
6. Calculate a comparison area using a defensible projected/geodesic method and show discrepancies with reported area for human review.
7. Mark verification status as `unreviewed`, `source_checked`, `official_verified`, `rejected` or `superseded`; only assign `official_verified` after review against an authoritative record.
8. Create a new immutable boundary/permission version and provenance entries. Never overwrite an earlier boundary.

Shapefile ingestion must handle sidecar files, encoding and truncated field names. The import report should expose warnings and reject ambiguous or incomplete inputs explicitly.

### 7.2 Manual digitization

The UI may allow an operator to select/create a state, district and site; draw/edit a polygon; enter site facts, reported area, validity dates, operational parameters and document references. The stored source type is `manual_digitization`; verification remains `unverified` until checked against authoritative evidence. A manually drawn polygon must never be displayed or assessed as an official boundary without a conspicuous status label.

Record the editor identity (once operator identity is available), timestamp, client/tool version, original and revised geometries, entered attributes and change reason. A digitized boundary may support exploratory analysis but must not silently enter a permission-compliance assessment as an authoritative extent.

### 7.3 Historical permissions and time-aware matching

Store permission instruments separately from their versions. A version includes validity interval, recorded interval, boundary reference (if documented), permitted parameters/conditions, amendment/supersession reference, source documents and verification state. Parameters should be structured for comparable fields where possible; source text and document links remain available because conditions may not be reducible to a single field.

For each satellite change interval:

1. Define the observation interval and uncertainty in event timing. Annual composites do not establish an exact disturbance date.
2. Retrieve **verified** permission versions whose valid-time interval intersects the observation interval.
3. If an event interval crosses a permission change/expiry date, assess the intersecting subintervals separately; if the timing cannot be resolved, mark the result temporally indeterminate.
4. Use the boundary version referenced by the applicable permission version, not the latest boundary by default.
5. Compare the candidate geometry to that boundary using a documented positional uncertainty/tolerance derived from source accuracy and pixel support. Do not apply a universal arbitrary buffer.
6. Compare other parameters only when they are present, structured, verified and relevant to the event; record missing conditions as unknown.
7. Emit statuses such as `within_verified_boundary`, `outside_verified_boundary_candidate`, `no_verified_permission_for_period`, `boundary_or_period_ambiguous`, or `insufficient_evidence`.
8. Route potential inconsistencies for human/document review. Reports must say “potential spatial/temporal inconsistency” and state that satellite evidence alone does not establish a legal violation.

```mermaid
flowchart TD
    A[Upload official file or draw geometry] --> B[Preserve original and source metadata]
    B --> C[Validate CRS, geometry, attributes, dates and reported area]
    C --> D{Validation passed?}
    D -->|No| E[Return explicit errors and warnings for correction]
    D -->|Yes| F[Create immutable draft boundary version]
    F --> G[Review source document and geometry]
    G --> H{Authoritative evidence sufficient?}
    H -->|No| I[Keep unverified; exploratory use only]
    H -->|Yes| J[Mark reviewed/verified with reviewer and evidence]
    I --> K[Versioned history and audit trail]
    J --> K
    K --> L[Available to time-aware assessment only by status]
```

## 8. National geographic and satellite data architecture

### 8.1 Geographic hierarchy

Represent the hierarchy as **India → State → District → Mining Site**. Use stable codes from an authoritative administrative source where available, store the source/version/date, and retain prior administrative geometries when boundaries or identifiers change. A site may intersect more than one district or state; if that is possible, model site-to-region association as a many-to-many spatial relationship rather than forcing one administrative parent.

Mine sites are not assumed to be points only: store a point/centroid for overview/navigation and separate versioned polygons for analysis extents and permissions. Do not create site or permission polygons from generic mine coordinates.

Spatial queries use PostGIS geometry indexes and bounding-box filtering followed by exact spatial predicates. National maps use simplified/vector-tiled boundaries at small scales; site-scale maps use detailed geometry. Queries for observations/results should be filtered by site, period, sensor and run before spatial intersection. Additional states/districts are onboarded through data ingestion and validation, not code-specific hard-coding.

### 8.2 Satellite data catalog

The centralized catalog records:

- Platform, instrument, sensor and source provider/collection.
- Product ID, acquisition timestamp and spatial footprint.
- Sensor-specific metadata (e.g. S1 orbit/polarization; S2 cloud metadata).
- Product/process level and source processing version.
- Valid coverage and valid-pixel counts under a named mask/configuration.
- Availability/ingestion state, missing periods and provider errors.
- Derived products, output storage URIs/checksums and lineage.

Observation catalog state is distinct from processing-job state. A scene can be available but not used; a site can have acquisitions but inadequate valid pixels. Diagnostics return actual counts and completeness percentages only after a real query, including the denominator, period, mask, sensor and query timestamp.

Historical analysis, annual composites and periodic monitoring use the same job/run model. An algorithm revision creates a new run over the same source observations. The UI should permit comparison only when site geometry, time window, grid, class definitions and evaluation protocol are compatible or should flag the mismatch.

## 9. Processing jobs and reproducibility

### 9.1 Asynchronous processing

Background processing is required for catalog searches, raster compositing, change detection, exports, validation and reporting. Do not execute these operations synchronously inside ordinary HTTP request lifetimes.

Celery + Redis is a reasonable initial queue choice because the work is Python-based and comprises independent CPU/I/O tasks. It is not the only choice: RQ or Dramatiq can be simpler for a small deployment; a managed queue may reduce operations in a cloud deployment. Select only one broker/queue implementation initially. Redis is a task broker/cache, not the durable system of record; job state and outputs live in PostgreSQL/object storage.

Worker queues may be separated by resource profile (catalog/I/O, CPU geospatial, report) after measured load warrants it. Set per-job timeouts, retries with backoff for transient provider errors, idempotency keys and concurrency limits. A persistent job record must exist before enqueue. A reconciliation task should detect jobs stuck between DB and broker state.

### 9.2 Job fields and lifecycle

Every job records:

- Job ID, requested task, site and immutable AOI/boundary version.
- Observation start/end, sensor(s), source/product collection and requested cadence.
- Processing parameters, algorithm/model version, code/container version, random seed if applicable.
- Requested-by/source context, timestamps, status, retries and stage events.
- Input and output artifact references, checksums and data provenance.
- Error code, stage and non-sensitive diagnostic message when failed.

```mermaid
stateDiagram-v2
    [*] --> Submitted
    Submitted --> Validating
    Validating --> Rejected: invalid request or unavailable required inputs
    Validating --> Queued: request and readiness checks pass
    Queued --> Running
    Running --> Succeeded: all required outputs persisted
    Running --> PartiallySucceeded: optional branch failed, partial output explicitly allowed
    Running --> RetryableFailure: transient provider or worker failure
    RetryableFailure --> Queued: retry limit not reached
    RetryableFailure --> Failed: retry limit reached
    Running --> Failed: non-retryable processing error
    Submitted --> Cancelled
    Queued --> Cancelled
    Running --> CancelRequested
    CancelRequested --> Cancelled
    Succeeded --> [*]
    PartiallySucceeded --> [*]
    Failed --> [*]
    Rejected --> [*]
    Cancelled --> [*]
```

`PartiallySucceeded` is only valid when the requested task explicitly allows independent branches to complete; missing branches and outputs must be enumerated. Otherwise, a required branch failure fails the job.

## 10. Validation and performance evaluation

### 10.1 Reference sample collection

Build a versioned reference protocol before evaluation. Samples should be collected from temporally matched, higher-resolution imagery, verified maps/documents or field observations where available. Record source, date, spatial accuracy, interpreter, label definition and confidence. Reference labels must not be copied from MineWatch output.

Use a stratified sample design representing disturbance and non-disturbance, relevant land-cover/confounder classes, spatial zones and years. Include candidate and non-candidate areas so omission errors can be measured. Preserve ambiguous labels as `uncertain`/`unknown`; do not force a class. A sampling plan must define minimum mapping unit and whether the target is pixel-level, object-level or area-level.

### 10.2 Training and testing separation

Where Random Forest or another supervised method is tested:

- Separate training and evaluation samples geographically (spatial blocks or held-out mines) to reduce spatial leakage.
- Preserve a held-out year or period for temporal generalization testing.
- Do not tune thresholds or features on the final independent test set.
- Keep reference samples, label revisions and split assignments versioned.
- Compare S1-only, S2-only and fused approaches on matched sites, periods, target definitions and samples.

An independent evaluation set is required for any reported generalization metric. If independent reference data are unavailable, report descriptive results and state that accuracy is unevaluated.

### 10.3 Metrics

For a binary disturbance class, define the confusion matrix against independent reference data:

|  | Reference disturbance | Reference non-disturbance |
|---|---:|---:|
| Predicted disturbance | TP | FP |
| Predicted non-disturbance | FN | TN |

- **Precision (user's accuracy):** `TP / (TP + FP)` — fraction of predicted disturbance supported by reference.
- **Recall (sensitivity/producer's accuracy):** `TP / (TP + FN)` — fraction of reference disturbance detected.
- **F1-score:** harmonic mean of precision and recall.
- **IoU/Jaccard:** `TP / (TP + FP + FN)` — overlap of predicted and reference disturbance.
- Also report specificity, balanced accuracy and class support where meaningful.

Compute year-wise metrics and pooled metrics; do not let pooled values conceal poor performance in specific years or sites. Report confidence intervals/design-aware uncertainty and area-adjusted estimates when the sampling design supports them. State whether metrics are pixel-, object- or area-based. For boundary assessment, separately report geometric overlap/distance and the percentage of candidate area in each status class; do not call those classification accuracy metrics.

### 10.4 Sensitivity analysis

Vary scientifically defensible settings and report their effect on candidate area, spatial pattern and metrics:

- Seasonal window and composite method.
- Cloud/shadow masking and valid-pixel threshold.
- S1 orbit/polarization consistency, filtering and temporal aggregation.
- Index/threshold or classifier configuration.
- Minimum mapping unit, polygonization and smoothing.
- Grid resolution/resampling.
- Boundary positional uncertainty/tolerance.
- Candidate time uncertainty and permission-version selection.

Do not select a single configuration only because it maximizes a test-set score. Document calibration data separately from final independent evaluation.

## 11. Algorithm and technology selection

### 11.1 Algorithm comparison

| Method | Appropriate use | Advantages | Limitations and safeguards |
|---|---|---|---|
| Threshold-based | Transparent exploratory baseline on a defined index/backscatter change measure. | Simple, reproducible and easy to inspect. | Thresholds vary by site, season, sensor and processing; bare fields/construction can trigger false positives. Calibrate on training/validation data only; preserve continuous score and sensitivity tests. |
| Spectral-index based | S2 vegetation loss, exposed soil and moisture/soil contrast. | Interpretable, low feature complexity, suitable for a baseline. | Indices are not mine-specific; soil, crops, burn scars and construction overlap. Cloud masking and same-season comparisons are essential. |
| Radar change detection | S1 temporal changes, including cloud-prone periods. | All-weather/night acquisitions and complementary response to surface structure/moisture. | Speckle, orbit/incidence geometry, moisture and vegetation effects can dominate; use compatible acquisitions and do not infer land-cover class from backscatter alone. |
| Multi-temporal change detection | Seasonal/annual trajectories, abrupt and persistent change. | Reduces single-date noise and supports change timing intervals. | Annual composites blur exact event timing; irregular observations and cloud seasons bias detection. Report the observation interval/temporal uncertainty. |
| Random Forest | Supervised classification with representative, independently labeled training data. | Handles nonlinear feature interactions, relatively robust, interpretable feature importance. | Requires reliable labels and class balance; leakage and domain shift inflate scores. Use spatial/temporal holdouts, tuning only on training/validation data, and an independent final test. |
| Sensor fusion | Complementary S1/S2 evidence with matched data availability. | May improve temporal coverage and distinguish optical/radar-specific behavior. | Unequal observation timing/resolution/missingness can bias results. Preserve sensor-only baselines, masks and feature provenance; compare like-for-like evaluation. |

**Recommended sequence:** Begin with transparent index/threshold and multi-temporal baselines for S1 and S2 independently. Add decision-level fusion. Evaluate Random Forest only after sufficient independent reference labels and spatial/temporal splits are available. Do not begin with a deep model or claim a universally optimal model.

### 11.2 Technology selection

| Technology | Decision and rationale | Advantages | Limitations/alternatives |
|---|---|---|---|
| React | Use for dashboard SPA. | Mature component ecosystem and map/chart integration. | Requires frontend build/test discipline. |
| TypeScript | Prefer over plain JavaScript. | Static checks for API payloads, UI state and domain distinctions (candidate vs verified record). | Adds compile/configuration setup; worthwhile for a multi-module application. |
| FastAPI | Use for Python API. | Typed request/response validation, OpenAPI and async-friendly API layer. | Do not use async endpoints to disguise long-running raster work; enqueue it. |
| Pydantic | Use for API/config validation. | Enforces request contracts and explicit configuration validation. | Database constraints remain necessary; application validation alone is insufficient. |
| PostgreSQL + PostGIS | Use as authoritative metadata and vector store. | Transactions, spatial indexes, valid-time queries and robust geospatial predicates. | Not a raster warehouse; large raster payloads belong in object storage. |
| Google Earth Engine | Use as an optional/provider-adapted archive and processing backend. | Broad satellite catalog and scalable remote computation. | Terms/quotas/export limits/provider dependency; verify suitability, exact site availability and reproducibility of collection/version. Alternatives include CDSE APIs and local/cloud processing. |
| Rasterio | Use for raster inspection, reprojection, masks and COG workflows. | Mature GDAL-based raster operations and explicit I/O. | Not a distributed compute engine by itself; resource planning matters. |
| GeoPandas | Use for vector QA and moderate-size local geospatial data. | Familiar tabular/vector workflow and CRS-aware operations. | Large nationwide operations should use PostGIS, vector tiles or distributed processing rather than loading all features in memory. |
| NumPy | Use for array operations. | Efficient numeric primitives and broad ecosystem. | Low-level array code needs explicit nodata/mask handling. |
| Pandas | Use for metadata, metrics and moderate tabular processing. | Convenient analysis and reporting. | Avoid loading national-scale inventories/results entirely into memory. |
| Scikit-learn | Use only for baseline supervised models (e.g. Random Forest) after reference design is ready. | Mature evaluation, preprocessing and model APIs. | Does not solve weak labels, spatial leakage or domain shift; complex models are not justified without adequate independent data. |
| MapLibre GL JS | Preferred map renderer for national-to-site navigation and vector tiles. | WebGL rendering and scalable tiled layers. | Requires tile/style infrastructure. Leaflet is a simpler alternative for a small pilot or low feature density. |
| Recharts | Use for standard dashboard charts. | Simple React integration for time series and summary charts. | Large dense time series may need downsampling and/or a specialized plotting library. |
| Celery + Redis | Proposed initial asynchronous queue. | Python task ecosystem, retries and separate workers. | Redis is not durable job storage; persistence and reconciliation live in PostgreSQL. RQ/Dramatiq or managed queues are alternatives. |
| Docker | Use to package API, worker and supporting services consistently. | Repeatable environments and separation of API/worker processes. | Containerization is not orchestration or high availability by itself. Avoid introducing Kubernetes until justified. |
| Object storage + COG | Required logical capability for large raster outputs and documents. | Scalable file storage and efficient windowed raster access. | Requires lifecycle, access-control, backup and URL-expiry policies. Provider may be S3-compatible or managed cloud storage. |

## 12. Permission validation and governance

```mermaid
flowchart TD
    A[Versioned disturbance candidate with event interval] --> B[Check candidate quality and spatial uncertainty]
    B --> C[Retrieve permission versions intersecting event interval]
    C --> D{Verified applicable version available?}
    D -->|No| E[Status: no verified permission or temporal ambiguity]
    D -->|Yes| F[Select boundary tied to that permission version]
    F --> G[Compare candidate geometry using documented positional uncertainty]
    G --> H[Check relevant verified operational parameters and conditions]
    H --> I{Potential inconsistency detected?}
    I -->|No| J[Status: no spatial inconsistency detected]
    I -->|Yes| K[Status: potential spatial/temporal inconsistency]
    E --> L[Human review of source documents and context]
    J --> L
    K --> L
    L --> M[Record reviewer outcome, evidence and unresolved uncertainty]
    M --> N[Report observation and assessment separately]
```

Potential mismatch states are investigative leads, not verdicts. The system must not show “illegal mine” or “violation confirmed” solely from a spatial overlay. Any legal determination belongs to competent authorities and requires interpretation of applicable instruments and evidence beyond this platform.

### Security and data governance

- No login page is required for the initial read-only dashboard. Do not equate “no login page” with permission to expose mutation endpoints publicly.
- Design future role scopes for viewer, analyst, boundary/permission operator, verifier and administrator. Roles are future requirements, not implemented here.
- Require audit events for boundary/permission uploads, edits, verification, status transitions, job submissions and report exports.
- Store source-document hashes, source URL/identifier, publication/record date, retrieval date, issuing authority and verification evidence.
- Restrict document storage with scoped access and expiring download links where documents are not intended for public access.
- Validate upload size/type, archive contents, geometry limits, CRS and embedded metadata. Treat documents and filenames as untrusted input.
- Apply API rate limits, request-size limits, CORS allowlists, TLS, secret management, dependency/container scanning and structured logs at deployment time.
- Keep public dashboard responses separate from internal review notes or restricted documents.

## 13. Research workflow and diagrams

### 13.1 End-to-end research workflow

```mermaid
flowchart TD
    A[Select candidate mine and research period] --> B[Data readiness gate]
    B --> B1[Inventory Sentinel-1 and Sentinel-2]
    B --> B2[Collect official boundary and permission documents]
    B --> B3[Secure independent reference-data plan]
    B1 --> C{Required inputs adequate?}
    B2 --> C
    B3 --> C
    C -->|No| D[Document gaps, narrow scope or select another candidate]
    C -->|Yes| E[Freeze site, permission and analysis-period versions]
    E --> F[Run S2-only experiment]
    E --> G[Run S1-only experiment]
    E --> H[Run fused experiment]
    F --> I[Temporal monitoring and candidate outputs]
    G --> I
    H --> I
    I --> J[Independent validation by site/year/sensor]
    J --> K[Time-aware permission comparison]
    K --> L[Human review and uncertainty reporting]
    L --> M[Reproducible maps, metrics and report]
```

### 13.2 Data preprocessing flow

```mermaid
flowchart TD
    A[Observation inventory] --> B[AOI and date filtering]
    B --> C{Sensor}
    C -->|S2| D[Surface reflectance, cloud/shadow mask, valid-pixel counts]
    C -->|S1| E[GRD selection, orbit/polarization checks, terrain/quality masks]
    D --> F[Seasonal composite and spectral indicators]
    E --> G[Comparable SAR features and temporal indicators]
    F --> H[Target grid and projection alignment]
    G --> H
    H --> I[Persist parameters, masks, collection IDs and checksums]
    I --> J[Prepared versioned inputs]
```

### 13.3 Validation workflow

```mermaid
flowchart TD
    A[Define target class, unit and minimum mapping unit] --> B[Design stratified reference sample]
    B --> C[Collect independent time-matched evidence]
    C --> D[Label with source, date, interpreter and confidence]
    D --> E[Mark ambiguous samples unknown; adjudicate if possible]
    E --> F[Assign spatial blocks and held-out year/site]
    F --> G[Train/tune on training and validation partitions only]
    G --> H[Freeze model and processing configuration]
    H --> I[Evaluate on independent held-out samples]
    I --> J[Confusion matrix, precision, recall, F1, IoU and uncertainty]
    J --> K[Repeat year-wise and by sensor/site]
    K --> L[Sensitivity analysis and limitations]
```

### 13.4 National-to-site navigation

```mermaid
flowchart LR
    N[India national overview] --> S[Select state]
    S --> D[Select district]
    D --> M[Select mining site]
    M --> P[Site profile and record status]
    P --> T[Select year/season and sensor experiment]
    T --> R[Map candidates, observations and verified permissions]
    R --> V[Review provenance, validation and assessment flags]
```

## 14. Folder structure proposal

This is a target structure for a later implementation phase. **The directories and source files below have not been created**; only this architecture document is being added.

```text
minewatch/
├── docs/
│   ├── architecture/
│   │   └── system-architecture.md
│   ├── research/
│   └── operations/
├── frontend/
│   ├── public/
│   └── src/
│       ├── app/
│       ├── pages/
│       ├── components/
│       ├── maps/
│       ├── charts/
│       ├── api/
│       ├── domain/
│       └── styles/
├── backend/
│   ├── app/
│   │   ├── api/v1/
│   │   ├── core/
│   │   ├── db/
│   │   ├── models/
│   │   ├── schemas/
│   │   ├── repositories/
│   │   ├── services/
│   │   │   ├── regions/
│   │   │   ├── sites/
│   │   │   ├── boundaries/
│   │   │   ├── permissions/
│   │   │   ├── observations/
│   │   │   ├── jobs/
│   │   │   ├── validation/
│   │   │   └── reporting/
│   │   ├── processing/
│   │   │   ├── sentinel1/
│   │   │   ├── sentinel2/
│   │   │   ├── fusion/
│   │   │   ├── temporal/
│   │   │   ├── terrain/
│   │   │   └── permission_assessment/
│   │   ├── providers/
│   │   │   ├── gee/
│   │   │   ├── catalog/
│   │   │   └── object_storage/
│   │   └── workers/
│   ├── migrations/
│   └── tests/
├── config/
│   ├── schemas/
│   └── examples/
├── data/
│   ├── incoming/
│   ├── staging/
│   ├── derived/
│   └── reports/
├── deployment/
│   ├── containers/
│   └── environments/
└── tests/
    ├── integration/
    └── end_to_end/
```

`data/` is a logical development layout, not a recommendation to commit satellite data, permission documents or generated artifacts to Git. Production files should use configured object storage. `config/examples/` should contain non-sensitive schemas/examples only, never credentials or fabricated research results.

## 15. Risks, trade-offs and controls

| Risk | Consequence | Architectural control |
|---|---|---|
| No authoritative historical lease geometry for a chosen mine | Spatial legal comparison cannot be supported. | Site readiness gate; explicit unverified status; no substitute hand-drawn “official” boundary. |
| Satellite candidate mistaken for a violation | Reputational/legal harm and invalid science. | Separate candidate and permission assessment models; conservative labels; human review and disclaimers. |
| Uneven optical/SAR availability | Biased year/sensor comparison. | Availability diagnostics, valid-pixel denominators, explicit masks and comparable windows. |
| Provider dependence/quotas | Reprocessing or monitoring interruptions. | Provider adapter, pinned inputs/configurations, durable exported outputs and local verification path. |
| Poor reference labels or leakage | Inflated evaluation metrics. | Independent samples, spatial/temporal splits, immutable evaluation set and year-wise reports. |
| Large raster/vector payloads | Slow API/maps and database pressure. | Object storage, COGs, tiling, spatial indexes, pagination and asynchronous jobs. |
| Boundary edit overwrites history | Incorrect historical assessment and loss of audit trail. | Append-only versions, valid/recorded time, checksums and audit events. |
| Ambiguous permission terms | Misclassification of authorized conditions. | Preserve source documents, structured fields with provenance, unknown/ambiguous states and expert review. |
| National scale adopted too early | High storage/compute and operations cost. | Pilot site first; benchmark workflows; scale worker and partitioning strategy from observed load. |

## 16. Proposed architecture acceptance gates

Before Phase 4 implementation, approve or revise:

1. The first pilot site and the documentary/data-readiness criteria for accepting it.
2. Whether GEE is acceptable for the intended project use and which processing outputs must be preserved outside GEE.
3. The first baseline experiments and analysis periods, preserving separate S1-only, S2-only and fused results.
4. The boundary/permission verification statuses and the meaning of each assessment label.
5. The reference-data collection plan, sampling design and evaluation split strategy.
6. The initial storage/deployment environment and access policy for public reads versus boundary/permission writes.

This document is a proposed design. It does not claim that MineWatch software, APIs, schemas, datasets, boundary records, processing pipelines or results have been implemented or tested.
