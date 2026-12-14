"""Building stock per official mahalle: District 14.

Counts buildings (OSM + Microsoft), footprint, levels, height and the share of
small buildings, then derives net residential density and net FAR using the
residential land-use area, which is what gross FAR hides.

Output:
  out14/region14_building_stock.csv   one row per official mahalle
  out14/building_stock14.json         district totals and notes
"""
import csv
import json
import math
import os
from collections import defaultdict

BASE = os.path.dirname(os.path.abspath(__file__))
D14 = os.path.join(BASE, "data14")
OUT = os.path.join(BASE, "out14")
M_LAT = 111320.0
M_LON = 111320.0 * math.cos(math.radians(35.665))
LOW_LEVELS = 2.0

bd = __import__("shapely.geometry", fromlist=["shape"]).shape(
    json.load(open(os.path.join(D14, "boundary_14.geojson")))["geometry"])

official = []
for f in json.load(open(os.path.join(D14, "official_mahalle14.geojson")))["features"]:
    p = f["properties"]
    g = __import__("shapely.geometry", fromlist=["shape"]).shape(f["geometry"]).intersection(bd)
    if not g.is_empty:
        official.append({"name": p["name"], "population": p["population"] or 0,
                         "geom": g, "area_km2": g.area * M_LAT * M_LON / 1e6})

buildings = list(csv.DictReader(open(os.path.join(OUT, "region14_buildings_merged.csv"),
                                    encoding="utf-8-sig")))
osm_buildings = list(csv.DictReader(open(os.path.join(OUT, "region14_buildings_all.csv"),
                                         encoding="utf-8-sig")))
landuse = list(csv.DictReader(open(os.path.join(OUT, "region14_landuse.csv"),
                                   encoding="utf-8-sig")))

# residential land-use area per mahalle
res_area = {o["name"]: 0.0 for o in official}
for r in landuse:
    if r["type"] != "residential":
        continue
    try:
        lon, lat, area = float(r["lon"]), float(r["lat"]), float(r["area_m2"] or 0)
    except (ValueError, TypeError):
        continue
    pt = __import__("shapely.geometry", fromlist=["Point"]).Point(lon, lat)
    for o in official:
        if o["geom"].contains(pt):
            res_area[o["name"]] += area
            break

# known levels median for untagged (from merged OSM levels)
known_levels = sorted(float(b["levels"]) for b in buildings
                     if b["levels"] and float(b["levels"]) >= 1)
assumed = known_levels[len(known_levels) // 2] if known_levels else 2.0

acc = {o["name"]: {
    "buildings": 0, "footprint": 0.0, "floor_low": 0.0, "floor_est": 0.0,
    "levels_known": 0, "small": 0, "areas": [], "levels": [],
} for o in official}
heights = {o["name"]: [] for o in official}

for b in buildings:
    try:
        lon, lat, area = float(b["lon"]), float(b["lat"]), float(b["area_m2"] or 0)
    except (ValueError, TypeError):
        continue
    pt = __import__("shapely.geometry", fromlist=["Point"]).Point(lon, lat)
    owner = None
    for o in official:
        if o["geom"].contains(pt):
            owner = o["name"]
            break
    if owner is None:
        continue
    a = acc[owner]
    a["buildings"] += 1
    a["footprint"] += area
    a["areas"].append(area)
    try:
        lv = float(b["levels"])
    except (TypeError, ValueError):
        lv = None
    if lv and lv >= 1:
        a["levels_known"] += 1
        a["levels"].append(lv)
        a["floor_est"] += area * lv
        a["floor_low"] += area * lv
    else:
        a["floor_est"] += area * assumed
        a["floor_low"] += area * LOW_LEVELS
    if area < 50:
        a["small"] += 1

# height from OSM buildings_all
for b in osm_buildings:
    h = b.get("height")
    if not h:
        continue
    try:
        height = float(h)
        lon, lat = float(b["lon"]), float(b["lat"])
    except (ValueError, TypeError):
        continue
    pt = __import__("shapely.geometry", fromlist=["Point"]).Point(lon, lat)
    for o in official:
        if o["geom"].contains(pt):
            heights[o["name"]].append(height)
            break

rows = []
for o in sorted(official, key=lambda x: -x["population"]):
    name = o["name"]
    a = acc[name]
    n = a["buildings"] or 1
    hs = sorted(heights[name])
    levels = a["levels"]
    rows.append({
        "mahalle": name,
        "area_km2": round(o["area_km2"], 3),
        "population": o["population"],
        "buildings": a["buildings"],
        "buildings_per_km2": round(a["buildings"] / o["area_km2"]) if o["area_km2"] else 0,
        "footprint_km2": round(a["footprint"] / 1e6, 3),
        "footprint_pct": round(a["footprint"] / (o["area_km2"] * 1e6) * 100, 1),
        "floor_km2_low": round(a["floor_low"] / 1e6, 3),
        "floor_km2_est": round(a["floor_est"] / 1e6, 3),
        "far_gross_low": round(a["floor_low"] / (o["area_km2"] * 1e6), 3) if o["area_km2"] else 0,
        "far_gross_est": round(a["floor_est"] / (o["area_km2"] * 1e6), 3) if o["area_km2"] else 0,
        "levels_known_pct": round(a["levels_known"] / n * 100, 1),
        "median_levels_tagged": (sorted(levels)[len(levels) // 2] if levels else ""),
        "buildings_1_2_levels_pct": round(sum(1 for lv in levels if lv <= 2) / n * 100, 1) if levels else "",
        "buildings_3_5_levels_pct": round(sum(1 for lv in levels if 3 <= lv <= 5) / n * 100, 1) if levels else "",
        "buildings_6plus_levels_pct": round(sum(1 for lv in levels if lv >= 6) / n * 100, 1) if levels else "",
        "median_height_m": (hs[len(hs) // 2] if hs else ""),
        "p90_height_m": (hs[int(len(hs) * 0.9)] if hs else ""),
        "height_sample_n": len(hs),
        "median_building_area_m2": (sorted(a["areas"])[len(a["areas"]) // 2] if a["areas"] else ""),
        "buildings_under_50m2_pct": round(a["small"] / n * 100, 1),
        "residential_landuse_km2": round(res_area[name] / 1e6, 3),
        "net_density_person_per_ha_residential": round(o["population"] / (res_area[name] / 1e4), 1)
        if res_area[name] else "",
        "net_far_est": round(a["floor_est"] / res_area[name], 3) if res_area[name] else "",
        "floor_m2_per_person": round(a["floor_est"] / o["population"], 1) if o["population"] else "",
    })

with open(os.path.join(OUT, "region14_building_stock.csv"), "w", newline="",
          encoding="utf-8-sig") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
    w.writeheader()
    w.writerows(rows)

tot_buildings = sum(r["buildings"] for r in rows)
tot_foot = sum(r["footprint_km2"] for r in rows)
tot_floor = sum(r["floor_km2_est"] for r in rows)
tot_area = sum(r["area_km2"] for r in rows)
summary = {
    "official_mahalle": len(rows),
    "buildings": tot_buildings,
    "footprint_km2": round(tot_foot, 2),
    "footprint_pct": round(tot_foot / tot_area * 100, 1),
    "floor_km2_est": round(tot_floor, 2),
    "far_gross_est": round(tot_floor / tot_area, 3),
    "assumed_levels_for_missing": assumed,
    "low_levels_for_range": LOW_LEVELS,
    "height_sample_n": sum(r["height_sample_n"] for r in rows),
    "residential_landuse_km2": round(sum(r["residential_landuse_km2"] for r in rows), 2),
    "densest_net": sorted(rows, key=lambda r: -(r["net_density_person_per_ha_residential"] or 0))[:5],
    "note": ("Levels are tagged on only a small share of buildings, so FAR is a "
             "range, not a single number. Height comes from OSM only "
             "(Microsoft footprints carry no height). Net density divides "
             "population by residential land-use area."),
}
json.dump(summary, open(os.path.join(OUT, "building_stock14.json"), "w"),
          ensure_ascii=False, indent=1)
print(json.dumps({k: v for k, v in summary.items() if k != "densest_net"},
                 ensure_ascii=False, indent=1))
for r in rows[:6]:
    print(r["mahalle"], r["buildings"], r["far_gross_est"], r["median_height_m"], r["net_density_person_per_ha_residential"])
