# MineWatch Phase 7B — Study AOI and Reference Readiness

## Decision

**No final study AOI is selected.** The three candidate geometries are district-scale screening polygons. None is a verified mine footprint or official mining-permission boundary.

The strongest evidence currently remains **Noamundi–Joda–Barbil** as a conditional candidate for future work, not a selected site: it has continuous 2019–2024 district-scale archive coverage and the operator source documents the existence of an operating mine. Korba has the least diverse GRD orbit pattern in the annual screening reports and no final mine geometry. Sukinda has both orbit directions in the broad district inventory but also lacks a mine boundary and independent reference evidence.

## Candidate comparison

| Candidate | Sentinel-2 screening, 2019–2024 valid items | Sentinel-1 GRD screening | Sentinel-1 RTC live catalog | Historical imagery/ref interpretation | Official permission geometry | Feasibility |
|---|---|---|---:|---|---|---|
| Noamundi–Joda–Barbil | 444, 442, 458, 596, 709, 410 | 204, 189, 181, 186, 188, 181; both orbit directions | 1,153 items, 2019–2024; descending relative orbits 121/48 and ascending 85/158; VV/VH | Possible through Google Earth and high-resolution imagery, but no independent annotations acquired | Not acquired | Conditional only |
| Korba | 215, 194, 204, 324, 360, 208 | 135, 73, 58, 59, 57, 47; all descending in annual coverage report | 438 items, 2019–2024; descending relative orbits 19/92; VV/VH | Possible, but no mine footprint/reference evidence acquired | Not acquired | Lower evidence priority |
| Sukinda | 386, 384, 367, 489, 624, 335 | 145, 98, 92, 100, 108, 106; both orbit directions | 664 items, 2019–2024; descending 121/48 and ascending 85/158; VV/VH | Possible, but no mine footprint/reference evidence acquired | Not acquired | Comparable coverage, unresolved evidence |

Counts are catalog-item screens, not pixel-valid observations or mine-level revisit rates.

## Sentinel-1 RTC coverage

A live 2019–2024 RTC search found:

- Noamundi–Joda–Barbil: 1,153 items; ascending counts 353 and descending 800; relative orbits 85/158 ascending and 48/121 descending; all VV/VH.
- Korba: 438 items; all descending; relative orbits 19 and 92; all VV/VH.
- Sukinda: 664 items; ascending 179 and descending 485; relative orbits 85/158 ascending and 48/121 descending; all VV/VH.

These counts confirm collection coverage at district scale, not compatible footprint coverage for a final mine AOI.

For the existing 5 km Noamundi–Joda–Barbil screening subset, descending RTC relative-orbit 48 VV/VH item footprints did not cover the EPSG:32645 target grid. Existing Sentinel-1 outputs therefore remain absent.

Temporal overlap with Sentinel-2 is catalogually available, but exact same-geometry acquisition overlap must be recalculated after a mine AOI is approved.

## Final AOI status

The existing Phase 6B outputs use a derived 5 km circle clipped to the administrative district geometry. They must be retained but not represented as mining-site evidence.

Required for a final AOI:

1. Named mine operation and approximate location.
2. Approved mine or operator site polygon.
3. Official lease boundary or a documented decision not to assess permission.
4. CRS and 20 m grid snap decision.
5. RTC relative-orbit/footprint coverage.
6. Independent historical imagery/reference availability.

Until those gates are met, no candidate replaces the existing screening subset.

## Reference workflow

The GeoJSON template now requires:

- `sample_id`
- `site`
- geometry
- `observation_date`
- `comparison_date`
- `class_name`
- `evidence_source`
- `source_imagery_date`
- `reviewer`
- `confidence`
- `verification_status`
- `reviewer_notes`

`observation_date` is the date of the evidence, not annotation creation. Google Earth and other imagery are external interpretation sources and must not be labeled field-verified.

Current reference inventory: 0 observations.

## Research readiness

Phase 7C supervised experiments are not ready. Phase 7C may be considered only after:

- one approved mine AOI,
- real and aligned S1/S2 products for that AOI,
- spatially disjoint independent reference partitions,
- class and reviewer evidence,
- independent verification status.
