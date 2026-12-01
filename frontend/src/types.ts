export type PageKey =
  | "overview"
  | "sites"
  | "map"
  | "boundaries"
  | "permissions"
  | "monitoring"
  | "analytics"
  | "visual-explorer"
  | "diagnostics"
  | "reports";

export interface Site {
  id: string;
  name: string;
  commodity: string | null;
  mine_type: string;
  state_id: string | null;
  district_id: string | null;
  record_status: string;
  source_reference: string | null;
  created_at: string;
}

export interface BoundaryRecord {
  id: string;
  site_id: string;
  geometry: GeoJSON.Polygon | GeoJSON.MultiPolygon;
  source_type: string;
  verification_status: string;
  valid_from: string | null;
  valid_to: string | null;
  source_crs: string;
  area_m2: number;
  source_reference: string | null;
}

export interface Overview {
  states_with_records: number;
  districts_with_records: number;
  registered_sites: number;
  catalogued_observations: number;
  disturbance_candidates: number;
  processing_jobs: number;
  data_status: string;
}

export interface Permission {
  id: string;
  site_id: string;
  instrument_type: string;
  issuing_authority: string | null;
  instrument_reference: string | null;
  valid_from: string;
  valid_to: string | null;
  verification_status: string;
  source_reference: string | null;
}

export interface CoverageYear {
  status: string;
  total_observations: number | null;
  valid_observations: number | null;
  unique_acquisition_days: number | null;
  valid_acquisition_days?: number;
  monthly_valid: Record<string, number>;
  missing_months: number[] | null;
  longest_gap_days: number | null;
  catalog_footprint_union_pct: number | null;
  median_cloud_cover_pct: number | null;
  quality_rejections: Record<string, number>;
}

export interface CoverageSensor {
  status: string;
  collection_id: string;
  years: Record<string, CoverageYear>;
}

export interface CoverageCandidate {
  name: string;
  screening_districts: string[];
  status: string;
  sensors: Record<string, CoverageSensor>;
}

export interface CoverageSummary {
  generated_at_utc: string;
  coverage_scope: string;
  candidates: Record<string, CoverageCandidate>;
  ancillary_data?: Record<string, unknown>;
}
