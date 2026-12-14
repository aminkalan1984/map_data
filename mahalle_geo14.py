"""Shared geography helper for District 14.

Single place for the 21-official / 25-OSM mahalle reconciliation.  Both
17_access14.py and 41_geography_check14.py import from here, so the geometry
logic lives once.

Definition used everywhere:
  share_of_osm_area_pct = 100 * (overlap area) / (area of the OSM mahalle).
It answers "how much of this OSM mahalle sits inside the chosen official
mahalle".  It is NOT a share of the total overlap.
"""
import json
import math

from shapely.geometry import shape

M_LAT = 111320.0
M_LON = 111320.0 * math.cos(math.radians(35.665))


def km2(geom):
    return geom.area * M_LAT * M_LON / 1e6


def load_official(path):
    """name -> geometry for the 21 official mahalles."""
    out = {}
    for f in json.load(open(path, encoding="utf-8"))["features"]:
        p = f["properties"]
        out[p["name"]] = shape(f["geometry"])
    return out


def load_osm_mahalles(path, level="11"):
    """name -> geometry for the OSM mahalles at the given admin level."""
    out = {}
    for f in json.load(open(path, encoding="utf-8"))["features"]:
        p = f["properties"]
        if str(p.get("level")) == str(level):
            out[p["name"]] = shape(f["geometry"])
    return out


def dominant_official(geom, official_geoms):
    """Official mahalle with the largest overlap, and the share of `geom` it covers."""
    osm_area = km2(geom)
    parts = []
    for name, og in official_geoms.items():
        inter = geom.intersection(og)
        if not inter.is_empty:
            a = km2(inter)
            if a > 0:
                parts.append((a, name))
    if not parts:
        return {"official_mahalle": "", "overlap_km2": 0.0,
                "osm_area_km2": round(osm_area, 3), "share_of_osm_area_pct": 0.0,
                "second_official": ""}
    parts.sort(reverse=True)
    a, name = parts[0]
    share = round(a / osm_area * 100, 1) if osm_area else 0.0
    return {"official_mahalle": name, "overlap_km2": round(a, 3),
            "osm_area_km2": round(osm_area, 3), "share_of_osm_area_pct": share,
            "second_official": parts[1][1] if len(parts) > 1 else ""}


def build_crosswalk(osm_geoms, official_geoms):
    """One row per OSM mahalle, mapped to its dominant official mahalle."""
    rows = []
    for oname, og in sorted(osm_geoms.items()):
        d = dominant_official(og, official_geoms)
        rows.append({
            "osm_mahalle": oname,
            "official_mahalle": d["official_mahalle"],
            "overlap_km2": d["overlap_km2"],
            "osm_area_km2": d["osm_area_km2"],
            "share_of_osm_area_pct": d["share_of_osm_area_pct"],
            "exact_name_match": 1 if oname in official_geoms else 0,
            "second_official": d["second_official"],
        })
    return rows
