# MineWatch Phase 7B.1 — Candidate Mine AOI Comparison

## Decision

No candidate is ready for a final research AOI recommendation. The repository has no mine-specific official polygon, no dated boundary version and no independent reference observations. District-scale satellite counts cannot establish mine-AOI sensor coverage.

## Specific candidate inventory

| Candidate | Evidence available | Boundary evidence | RTC/S2 mine-AOI intersection | Reference feasibility | Status |
|---|---|---|---|---|---|
| Tata Steel Noamundi Mine | Operator source confirms an operating 1,160 ha iron-ore mine and 2030 lease expiry in a November 2024 account | No executed lease polygon or amendment history acquired | Unknown until a mine geometry is supplied | Historical Google Earth interpretation could be possible, but no observations reviewed | Conditional candidate; not selected |
| Gevra Project | Named open-pit coal complex within the Korba coalfield; Ministry/SECL context exists | No geospatial boundary acquired | Unknown | Potentially suitable if an official mine footprint and spatially disjoint test sectors are obtained | Blocking evidence missing |
| Kusmunda opencast mine | Named open-pit coal mine within the Korba context; no project-specific boundary acquired | No geospatial boundary acquired | Unknown | Potentially suitable; independent references and mine geometry missing | Blocking evidence missing |
| Sukinda chromite operations | Named valley/mineral-complex context and Odisha Mining Corporation operations require mine-specific verification | No geospatial boundary acquired | Unknown | Potentially suitable; mine boundaries and independent references missing | Blocking evidence missing |

No named candidate should be described as a final mine AOI until a source-verified polygon is loaded.

## Sensor compatibility

Existing RTC district counts and Sentinel-2 archive counts are evidence of regional catalog availability only. Mine-AOI footprint intersection, acquisition-orbit pairing, missing dates and valid-pixel coverage are not computable without the actual mine polygon.

The existing Phase 6B 5 km EPSG:32645 screening grid remains preserved. It is not a candidate mine AOI and must not be reused as one. A final AOI will require new clipping, resampling and RTC pairing.

## Primary recommendation

**No primary research site can be responsibly recommended at this stage.** Site selection remains unresolved.

Noamundi is the only candidate with a directly sourced mine-level operating account, but that account is not a boundary or independent reference source. It cannot overcome the missing-AOI and missing-reference gates.

## Phase 7C readiness

Supervised experiments remain disabled. A future final recommendation requires:

1. A source-verified mine polygon.
2. Dated official boundary versions, if permission assessment is included.
3. Sentinel-1 RTC and Sentinel-2 footprint intersection tests.
4. Spatially disjoint independent reference partitions.
5. Raster regeneration for the approved AOI.
