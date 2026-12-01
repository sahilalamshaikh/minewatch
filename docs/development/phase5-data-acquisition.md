# MineWatch Phase 5 — Data acquisition and coverage verification

## Status and scope

This phase implements a reproducible public-STAC inventory and publishes its results in the MineWatch data-diagnostics page. It does **not** download imagery, run preprocessing, train a model, detect disturbances, or determine permission compliance.

The proposed study-area coordinates and an existing `scripts/verify_stac_coverage.py` were not present in the inspected repository. The command initially failed with `No such file or directory`; the script has now been created and run. To avoid fabricating mine AOIs, the inventory uses source-defined administrative districts strictly as broad screening geometries. None is a final research AOI or lease boundary.

## Candidate screening geometries

The diagnostic uses the pinned geoBoundaries gbOpen India ADM2 source snapshot in [candidate_screening.geojson](../../data/aoi/candidate_screening.geojson). On first run it obtains the source metadata and simplified GeoJSON, validates the selected polygons, and records the source version, retrieval time, license and SHA-256 digest. Later runs use that snapshot; `--refresh-screening-aoi` explicitly refreshes it. Its underlying 2021 district dataset identifies its source as Pathways Data Pvt. Ltd. / `lgdirectory.gov.in` and carries an Open Data Commons Open Database License 1.0.

| Candidate | Administrative screening geometry | Approx. area | Screening CRS |
|---|---|---:|---|
| Noamundi–Joda–Barbil | Pashchimi Singhbhum, Jharkhand + Kendujhar, Odisha | 15,510.67 km² | EPSG:32645 |
| Korba Coalfield | Korba, Chhattisgarh | 6,602.41 km² | EPSG:32644 |
| Sukinda Valley | Jajapur, Odisha | 2,952.08 km² | EPSG:32645 |

These large district areas are not equivalent study footprints. Scene totals are therefore useful for archive discovery only and cannot be compared as per-mine revisit rates or evidence of mine-level coverage. A verified lease/site geometry or researcher-approved, documented AOI is required before site-specific availability is asserted.

## Catalogs and filters

The public Microsoft Planetary Computer STAC API was reachable on 2026-12-01. The following collections were verified by collection metadata requests and item searches:

| Data | Collection | Metadata screen |
|---|---|---|
| Sentinel-1 GRD | `sentinel-1-grd` | IW mode; VV and VH polarization metadata and matching assets required. Orbit direction and platform are retained in the report. |
| Sentinel-2 L2A | `sentinel-2-l2a` | B02, B04, B08, B11, B12 and SCL assets required; `eo:cloud_cover` must be at most 80% by default. |
| Landsat Collection 2 Level-2 | `landsat-c2-l2` | Landsat 8/9 only; blue, red, NIR, SWIR1, SWIR2 and QA_PIXEL assets required; scene cloud cover at most 80%. |
| Copernicus DEM GLO-30 | `cop-dem-glo-30` | Tile metadata and catalog footprint only; nominal GSD metadata reports 30 m. No elevation rasters were downloaded. |

The terms **total observations** and **valid observations** in the generated reports mean STAC items intersecting a screening polygon and items passing the catalog-metadata/asset screen, respectively. They are scene/item counts (multiple tiles can intersect one district on one date). “Valid” is not a valid-pixel count. Cloud/shadow masking, actual asset retrieval, raster integrity, valid-data fraction and DEM NoData checks were not performed.

The STAC collection endpoint and collections are directly inspectable at:

- [Planetary Computer STAC API](https://planetarycomputer.microsoft.com/api/stac/v1/)
- [Sentinel-1 GRD collection](https://planetarycomputer.microsoft.com/api/stac/v1/collections/sentinel-1-grd)
- [Sentinel-2 L2A collection](https://planetarycomputer.microsoft.com/api/stac/v1/collections/sentinel-2-l2a)
- [Landsat C2 L2 collection](https://planetarycomputer.microsoft.com/api/stac/v1/collections/landsat-c2-l2)
- [Copernicus DEM GLO-30 collection](https://planetarycomputer.microsoft.com/api/stac/v1/collections/cop-dem-glo-30)

## Actual 2019–2024 metadata-screened counts

Counts below are from the live STAC run against the administrative screening polygons. Annual values are catalog items passing the filters above. The full monthly and yearly distributions, acquisition days, cloud metadata, quality rejections, orbit directions, platforms, polarizations and catalog footprint-union percentages are in the generated CSV/JSON reports.

| Candidate screen | Sensor | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | Valid-screen months with no items |
|---|---|---:|---:|---:|---:|---:|---:|---|
| Noamundi–Joda–Barbil | Sentinel-1 GRD | 204 | 189 | 181 | 186 | 188 | 181 | None |
|  | Sentinel-2 L2A | 444 | 442 | 458 | 596 | 709 | 410 | None |
|  | Landsat 8/9 C2 L2 | 75 | 71 | 84 | 135 | 139 | 135 | None |
| Korba | Sentinel-1 GRD | 135 | 73 | 58 | 59 | 57 | 47 | None |
|  | Sentinel-2 L2A | 215 | 194 | 204 | 324 | 360 | 208 | None |
|  | Landsat 8/9 C2 L2 | 38 | 43 | 53 | 111 | 112 | 124 | July 2021 |
| Sukinda | Sentinel-1 GRD | 145 | 98 | 92 | 100 | 108 | 106 | None |
|  | Sentinel-2 L2A | 386 | 384 | 367 | 489 | 624 | 335 | None |
|  | Landsat 8/9 C2 L2 | 73 | 69 | 77 | 136 | 138 | 137 | August 2019 |

All three collections returned items for every candidate/year. No STAC collection/search or ancillary DEM query failed in the recorded run (`coverage_diagnostics.json` contains zero catalog-access failures). The catalog-footprint union intersected the full screening polygons for the quality-screened item footprints. This is not a clear-sky or valid-pixel coverage estimate.

Sentinel-2 scene-level cloud metadata is still a weak proxy for clear observations: a tile reporting 80% cloud may have much less than 20% valid AOI area, or a cloudy tile may leave a clear mine AOI. The monthly “no items” result therefore means no item passed the metadata screen, not no usable pixels exist in the archive. Landsat QA_PIXEL and Sentinel-2 SCL are available in the catalog asset metadata for later masking.

## DEM, protected areas and access limits

Copernicus DEM GLO-30 catalog items intersect all three screening geometries; their tile-footprint union covers the broad district geometries. Nominal GSD is 30 m. The pipeline does not fetch/read the DEM raster, so NoData regions and terrain suitability at a final mine AOI remain **unverified**. DEM is static terrain context, not a time series or an annual excavation-volume source.

No WDPA/WDPCA collection was found in the queried Planetary Computer STAC collection list. Protected Planet describes the WDPCA at [its data page](https://www.protectedplanet.net/en/data/wdpca); access and licensing must be checked before use. Protected-area boundaries are context only and must never substitute for mining-permission boundaries.

Microsoft Planetary Computer public STAC metadata searches work without project credentials. This phase records item IDs, collection, acquisition metadata, available asset keys, quality-screen result and item API endpoint. It deliberately does not download the archive or preserve signed asset URLs.

## AOI CRS and proposed analysis grid

The source screening polygons are WGS 84 (EPSG:4326), validated as non-empty and valid geometries. For later raster processing, the report proposes a **per-final-site** local UTM CRS: EPSG:32645 for the Jharkhand/Odisha and Jajapur screens, and EPSG:32644 for Korba. These are provisional screening-zone choices and must be recomputed against the final AOI.

For Sentinel-1/Sentinel-2 fusion, use a 20 m common grid to retain Sentinel-2 SWIR B11/B12 analytical scale, with fixed extent, transform, origin and pixel alignment across observation dates. Do not resample source data unnecessarily. Sentinel-1 GRD pixel spacing, actual processing resolution and acquisition geometry vary; retain orbit direction and compare compatible geometry. Keep Landsat analysis at its 30 m scale; resampling Landsat to 20 m does not add information. A direct three-sensor comparison must explicitly define the coarser comparison grid or report separate sensor-native results.

Indicators prepared for later processing (not calculated in this phase):

- NDVI: `(B08 - B04) / (B08 + B04)` at Sentinel-2 10 m band support.
- BSI: `((B11 + B04) - (B08 + B02)) / ((B11 + B04) + (B08 + B02))`, with the SWIR analysis on the 20 m grid.

## Google Earth Engine and Windows environment

The existing Earth Engine integration reported `project_missing`; it did not check credentials/authentication, and the `ee` Python package is absent. No Earth Engine collection/AOI/date query was claimed. Public STAC inventory is working independently.

The inspected machine is Linux x86_64 with Python 3.14.2, Pydantic 2.14.4 and pydantic-core 2.50.5. Importing the compiled Pydantic Core extension succeeds in the active `.venv`. No `.venv-stac`, Windows interpreter, PowerShell, `wsl.exe`, or Windows environment was accessible in this workspace, so the reported Windows `WinError 4551` could not be reproduced or diagnosed on that host. A CPython 3.14 `win_amd64` wheel for pydantic-core 2.50.5 is published and downloadable, so a compatible binary package exists; this does not establish that the user's local policy allows it to load. Do not disable or bypass WDAC. Reproduce in an organization-approved Windows/WSL environment and involve IT if WDAC blocks the module. The current Linux environment provides a working, policy-compliant WSL-like development option, but the user's WSL2 installation itself was not inspected.

## Generated files and dashboard

- `reports/stac_sentinel1_coverage_2019_2024.csv`
- `reports/stac_sentinel2_coverage_2019_2024.csv`
- `reports/stac_landsat_coverage_2019_2024.csv`
- `reports/coverage_summary.json`
- `reports/coverage_diagnostics.json`
- `reports/stac_items_2019_2024.jsonl.gz` (catalog metadata manifest; no raster assets)
- `data/aoi/candidate_screening.geojson` (source and geometry provenance included)

The versioned API exposes the summary at `GET /api/v1/diagnostics/coverage`; the dashboard Diagnostics page charts the annual and monthly metadata-screened observations for each screening candidate and shows missing months and metadata rejection reasons.

## What remains before selecting a primary site

This inventory establishes that all three broad administrative screening areas have archive observations in 2019–2024. It does **not** rank site-level suitability. A primary site should not be finalized until the study team obtains a specific mine AOI, verified time-valid historical lease/permission boundaries, and a feasible independent reference dataset. Candidate-specific permission-source and validation evidence must be assessed separately; missing boundary evidence blocks legal/non-compliance experiments, but does not preclude the independent surface-change benchmark.

## Candidate-site feasibility and permission/reference evidence

The comparison below combines the live district-scale archive screen above with a source review. It separates evidence about a mining area from the much higher bar of obtaining a legal, time-valid lease polygon. The administrative polygons are not mine locations and cannot support per-site performance comparisons.

| Candidate | Open-pit / site evidence | 2019–2024 archive screen (S1 / S2 / Landsat, items per year) | Official lease geometry and dates | Independent reference and spatial validation | Assessment |
|---|---|---|---|---|---|
| Noamundi–Joda–Barbil | Tata Steel's November 2024 account confirms an operating 1,160 ha Noamundi mine, reports mining since 1925, and states its lease expires in 2030. The account describes hills, mined-out areas, drilling and heavy machinery, which is consistent with surface mining but does not itself formally classify the operation as open-pit; confirm this from an approved mining plan or clearance record. The account is an operator source, not a lease instrument. Joda and Barbil were not separately verified in this pass. | Noamundi–Joda–Barbil screening area: S1 `204, 189, 181, 186, 188, 181`; S2 `444, 442, 458, 596, 709, 410`; Landsat `75, 71, 84, 135, 139, 135`. | No georeferenced lease polygon, dated boundary versions, permission documents, or complete validity history acquired. The operator-reported 2030 expiry is not sufficient for a legal spatial assessment. | No independent, time-matched mine-disturbance labels or access-confirmed high-resolution reference source found. Mine-level spatial holdout feasibility cannot be assessed without mine/pit polygons. | **Strongest conditional lead for an independent surface-change benchmark**, because operating history and approximate mine area are documented by the operator and archive metadata is continuous. The open-pit classification and key data gates remain unverified; not ready for final selection or permission-compliance claims. |
| Korba Coalfield | The candidate is a coalfield screening area, but a specific Korba open-cast mine/operator record was not verified from source documents in this pass. SECL's official site was identified, but its pages returned HTTP 403 to the research fetcher; the Ministry of Coal portal is accessible but is not a mine-boundary dataset. | Korba district: S1 `135, 73, 58, 59, 57, 47`; S2 `215, 194, 204, 324, 360, 208`; Landsat `38, 43, 53, 111, 112, 124`. Landsat metadata-screen gap: July 2021. | No site-specific lease identity, GIS boundary, validity dates, or historical boundary amendments verified. | No independent labels or imagery access terms established. Multiple-mine spatial holdouts are plausible at coalfield scale but unverified until individual mine footprints and sample areas are sourced. | Archive coverage exists at district scale. Lower counts than the larger Noamundi screen do not establish weaker mine-site coverage. Further site-specific documentary work is required. |
| Sukinda Valley | The candidate is the Jajapur district screening polygon, not a mine polygon. A specific operating open-cast chromite mine and its operator/lease were not verified in this source pass. The Odisha mining portal was reachable, but the inspected page exposed general delegated-power documents, not candidate-specific lease GIS or validity records. | Jajapur district: S1 `145, 98, 92, 100, 108, 106`; S2 `386, 384, 367, 489, 624, 335`; Landsat `73, 69, 77, 136, 138, 137`. Landsat metadata-screen gap: August 2019. | No site-specific lease identity, GIS boundary, validity dates, or historical boundary amendments verified. | No independent labels or access-confirmed reference collection found. Mine-level spatial holdout feasibility remains unknown. | Archive coverage exists at district scale, but site and permission evidence are insufficient to rank this as a primary research site. |

Item-count sequences are in year order 2019–2024, and use the metadata filters described above. They count intersecting catalog items, not unique acquisition dates, clear pixels, or valid mine-site observations. Differences are strongly affected by screening polygon size and must not be interpreted as a sensor-performance or revisit-rate comparison.

### Permission-data availability finding

**No public, downloadable, candidate-specific, time-valid lease-boundary dataset was verified for any of the three sites in this review.** This is a finding about the sources checked, not proof that records do not exist. Mine-level environmental clearance documents, operator statements, district boundaries, coal-block auction maps, and protected-area layers are not substitutes for the executed lease polygon and amendments. They may help locate primary documents but cannot alone establish the permitted spatial and temporal envelope.

Sources checked and what they establish:

- [Tata Steel: A Century Of Unearthing Progress](https://www.tata.com/newsroom/business/tata-steel-noamundi-100-years) (operator account, November 2024) provides the Noamundi operating history, approximate mine area, and a reported 2030 lease expiry. It does not publish a machine-readable legal boundary or complete historical permission record.
- [South Eastern Coalfields Limited](https://secl-cil.in/) is the relevant official operator portal for the Korba coalfield; the site returned HTTP 403 during this pass, so no mine-specific document was validated from it.
- [Odisha mining department portal](https://odishaminerals.gov.in/) was reachable, but the inspected content was general departmental material and did not provide a verified Sukinda lease polygon or time-valid record.
- [PARIVESH](https://parivesh.nic.in/) is accessible as an environmental-clearance application portal. Clearance records, where located, are supporting documents only and must be reconciled with the executed lease and approved boundary versions.
- The [geoBoundaries source snapshot](../../data/aoi/candidate_screening.geojson) is an administrative district dataset; it carries no mine or lease authority.

The next permission-data step is to request, from the relevant state mining directorate and/or leaseholder, the executed lease deed and renewal/amendment instruments, the approved georeferenced lease plan or coordinate schedule, and effective dates for every boundary version. Preserve source-document identifiers and verification status. Environmental clearance, mining plan, forest clearance, and consent conditions should be collected as separate, dated operational constraints rather than merged into one invented boundary.

### Reference-data and validation finding

No candidate-specific, independent reference labels or public benchmark with verified access and licensing were identified in this source review. The dashboard and reports therefore contain **no reference labels or accuracy results**. This absence is not evidence that suitable references cannot be obtained.

Before training or evaluation, obtain time-matched, higher-resolution reference imagery or authoritative mine survey/drone products with documented access rights; have qualified interpreters independently label active excavation, overburden/waste, infrastructure, water, reclamation, and non-mining bare ground. Keep reference interpretation independent of model inputs where possible, record image date and uncertainty, and reserve spatially disjoint mine sectors (not random neighboring pixels) for testing. A second interpreter or field/operator evidence should adjudicate ambiguous classes. If reference access is unavailable, limit conclusions to exploratory change candidates and do not report supervised accuracy as if independently validated.

The current district polygons are too broad to establish spatially disjoint mine-level train/test partitions. Candidate-level holdout suitability remains **unassessed** until verified mine footprints and representative operating/non-operating areas are available.

### Site recommendation and decision gate

Use **Noamundi as a conditional first site to investigate**, not as a finalized study site. It currently has the strongest direct operating-history evidence in this comparison, including the operator-reported mine area and lease expiry, and uninterrupted metadata-screened monthly coverage in the 2019–2024 district inventory. This evidence supports prioritizing document and reference-data requests; it does not establish a final AOI, permit polygon, historical legal status, or validation feasibility.

Do not begin site-specific processing or any potential non-compliance assessment until all of these gates are met:

1. Researcher-approved mine AOI, tied to a named operation and not inferred from the district screen.
2. Official lease geometry plus dated renewals/amendments covering the analysis years, or a formally documented decision to restrict the study to disturbance mapping without permission claims.
3. Independent reference-data source with access, date coverage, and spatial sampling plan confirmed.
4. Site-AOI STAC rerun with pixel-level cloud/shadow or radar usability checks, consistent acquisition-geometry stratification, and DEM raster/NoData inspection.

If gates 2 or 3 cannot be met, retain the sensor-comparison surface-disturbance benchmark as a separate, carefully qualified study and exclude legal-compliance conclusions.
