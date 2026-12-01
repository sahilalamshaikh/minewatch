from dataclasses import dataclass
from typing import Any

import geopandas as gpd
from pyproj import CRS, Geod
from shapely.geometry import MultiPolygon, Polygon, shape
from shapely.ops import transform
from shapely.validation import explain_validity


@dataclass(frozen=True)
class ValidatedGeometry:
    geometry: MultiPolygon
    source_crs: str
    area_m2: float


def validate_geometry(geojson_geometry: dict[str, Any], source_crs: str = "EPSG:4326") -> ValidatedGeometry:
    try:
        geometry = shape(geojson_geometry)
        crs = CRS.from_user_input(source_crs)
    except Exception as exc:
        raise ValueError(f"Geometry or CRS could not be parsed: {exc}") from exc

    if geometry.is_empty:
        raise ValueError("Geometry must not be empty")
    if not isinstance(geometry, (Polygon, MultiPolygon)):
        raise ValueError("Only Polygon and MultiPolygon geometries are supported")
    if not geometry.is_valid:
        raise ValueError(f"Invalid polygon geometry: {explain_validity(geometry)}")

    geographic = gpd.GeoSeries([geometry], crs=crs).to_crs("EPSG:4326").iloc[0]
    if geographic.is_empty or not geographic.is_valid:
        raise ValueError("Geometry is invalid after transformation to EPSG:4326")
    min_x, min_y, max_x, max_y = geographic.bounds
    if min_x < -180 or max_x > 180 or min_y < -90 or max_y > 90:
        raise ValueError("Transformed coordinates are outside valid longitude/latitude ranges")

    if isinstance(geographic, Polygon):
        geographic = MultiPolygon([geographic])

    geod = Geod(ellps="WGS84")
    area_m2, _ = geod.geometry_area_perimeter(geographic)
    if area_m2 == 0:
        raise ValueError("Polygon area must be greater than zero")
    return ValidatedGeometry(
        geometry=geographic,
        source_crs=crs.to_string(),
        area_m2=abs(float(area_m2)),
    )


def reproject_to_wgs84(geometry, source_crs):
    series = gpd.GeoSeries([geometry], crs=source_crs).to_crs("EPSG:4326")
    output = series.iloc[0]
    if isinstance(output, Polygon):
        return MultiPolygon([output])
    return output
