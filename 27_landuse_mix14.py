"""Land-use mix and per-capita public land per official mahalle: District 14.

Turns the land-use layer into planning indicators: share of each land-use
group, a Shannon entropy mix index (0 = single use, 1 = balanced), commercial
floor per person, and the share of military, cemetery, industrial and green
land that explains why gross density is misleading.

Output:
  out14/region14_landuse_mix.csv   one row per official mahalle
  out14/landuse_mix14.json        district totals and notes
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

bd = __import__("shapely.geometry", fromlist=["shape"]).shape(
    json.load(open(os.path.join(D14, "boundary_14.geojson")))["geometry"])

official = []
for f in json.load(open(os.path.join(D14, "official_mahalle14.geojson")))["features"]:
    p = f["properties"]
    g = __import__("shapely.geometry", fromlist=["shape"]).shape(f["geometry"]).intersection(bd)
    if not g.is_empty:
        official.append({"name": p["name"], "population": p["population"] or 0,
                         "geom": g, "area_km2": g.area * M_LAT * M_LON / 1e6})

landuse = list(csv.DictReader(open(os.path.join(OUT, "region14_landuse.csv"),
                                   encoding="utf-8-sig")))

GROUPS = {
    "residential": {"residential"},
    "commercial": {"commercial", "retail"},
    "industrial": {"industrial", "port", "quarry", "landfill"},
    "green": {"park", "grass", "forest", "recreation_ground", "garden", "meadow",
              "village_green", "playground", "pitch", "sports_centre", "shrubbery",
              "scrub", "wood", "farmland"},
    "military": {"military"},
    "cemetery": {"cemetery"},
    "education": {"education"},
    "religious": {"religious"},
    "water": {"water", "swimming_pool"},
    "construction": {"construction"},
}

def group_of(t):
    for k, v in GROUPS.items():
        if t in v:
            return k
    return "other"

acc = {o["name"]: defaultdict(float) for o in official}
for r in landuse:
    try:
        lon, lat = float(r["lon"]), float(r["lat"])
        area = float(r["area_m2"] or 0)
    except (ValueError, TypeError):
        continue
    t = r["type"]
    pt = __import__("shapely.geometry", fromlist=["Point"]).Point(lon, lat)
    owner = None
    for o in official:
        if o["geom"].contains(pt):
            owner = o["name"]
            break
    if owner is None:
        continue
    g = group_of(t)
    acc[owner][g] += area
    acc[owner]["total"] += area
    acc[owner][f"type_{t}"] += area

rows = []
for o in sorted(official, key=lambda x: -x["population"]):
    name = o["name"]
    a = acc[name]
    total = a["total"] or 1.0
    group_areas = {g: a.get(g, 0.0) for g in GROUPS}
    # entropy over groups with area
    probs = [group_areas[g] / total for g in GROUPS if group_areas[g] > 0]
    entropy = -sum(p * math.log(p) for p in probs) if probs else 0.0
    maxent = math.log(len(probs)) if len(probs) > 1 else 1.0
    mix = entropy / maxent if maxent else 0.0
    pop = o["population"]
    rows.append({
        "mahalle": name,
        "area_km2": round(o["area_km2"], 3),
        "population": pop,
        "landuse_total_km2": round(total / 1e6, 3),
        "landuse_coverage_pct": round(total / (o["area_km2"] * 1e6) * 100, 1),
        "residential_km2": round(group_areas["residential"] / 1e6, 3),
        "commercial_km2": round(group_areas["commercial"] / 1e6, 3),
        "industrial_km2": round(group_areas["industrial"] / 1e6, 3),
        "green_km2": round(group_areas["green"] / 1e6, 3),
        "military_km2": round(group_areas["military"] / 1e6, 3),
        "cemetery_km2": round(group_areas["cemetery"] / 1e6, 3),
        "education_km2": round(group_areas["education"] / 1e6, 3),
        "religious_km2": round(group_areas["religious"] / 1e6, 3),
        "water_km2": round(group_areas["water"] / 1e6, 3),
        "residential_share_pct": round(group_areas["residential"] / total * 100, 1),
        "commercial_share_pct": round(group_areas["commercial"] / total * 100, 1),
        "industrial_share_pct": round(group_areas["industrial"] / total * 100, 1),
        "green_share_pct": round(group_areas["green"] / total * 100, 1),
        "military_share_pct": round(group_areas["military"] / total * 100, 1),
        "cemetery_share_pct": round(group_areas["cemetery"] / total * 100, 1),
        "non_residential_share_pct": round((total - group_areas["residential"]) / total * 100, 1),
        "commercial_m2_per_person": round(group_areas["commercial"] / pop, 1) if pop else "",
        "green_m2_per_person": round(group_areas["green"] / 1e6 * 1e6 / pop, 1) if pop else "",
        "education_m2_per_person": round(group_areas["education"] / pop, 1) if pop else "",
        "landuse_groups_present": len(probs),
        "landuse_entropy": round(entropy, 3),
        "landuse_mix_index": round(mix, 3),
    })

with open(os.path.join(OUT, "region14_landuse_mix.csv"), "w", newline="",
          encoding="utf-8-sig") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
    w.writeheader()
    w.writerows(rows)

tot = sum(r["landuse_total_km2"] for r in rows)
summary = {
    "official_mahalle": len(rows),
    "landuse_total_km2": round(tot, 2),
    "green_km2": round(sum(r["green_km2"] for r in rows), 2),
    "military_km2": round(sum(r["military_km2"] for r in rows), 2),
    "military_share_pct": round(sum(r["military_km2"] for r in rows) / tot * 100, 1),
    "avg_mix_index": round(sum(r["landuse_mix_index"] for r in rows) / len(rows), 3),
    "lowest_mix": sorted(rows, key=lambda r: r["landuse_mix_index"])[:5],
    "highest_military": sorted(rows, key=lambda r: -r["military_km2"])[:5],
    "note": ("Entropy is computed over 10 land-use groups weighted by area; "
             "1 means balanced, 0 means single use. Coverage is the share of "
             "mahalle area that has any land-use polygon in OSM."),
}
json.dump(summary, open(os.path.join(OUT, "landuse_mix14.json"), "w"),
          ensure_ascii=False, indent=1)
print(json.dumps({k: v for k, v in summary.items() if k not in ("lowest_mix", "highest_military")},
                 ensure_ascii=False, indent=1))
for r in rows[:6]:
    print(r["mahalle"], r["landuse_mix_index"], r["military_km2"], r["commercial_m2_per_person"])
