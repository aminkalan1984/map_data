"""Urban quality, culture, sports, business diversity and data quality per official mahalle: District 14.

Counts sports facilities and their area, cultural venues, religious sites and
cemeteries, bike infrastructure, and business diversity (1 - HHI of POI
categories). Also measures OSM completeness against the Microsoft building
footprints and the share of POIs without a category.

Output:
  out14/region14_quality.csv   one row per official mahalle
  out14/quality14.json         district totals and notes
"""
import csv
import json
import math
import os
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict

BASE = os.path.dirname(os.path.abspath(__file__))
D14 = os.path.join(BASE, "data14")
OUT = os.path.join(BASE, "out14")
TILES = os.path.join(D14, "tiles")
M_LAT = 111320.0
M_LON = 111320.0 * math.cos(math.radians(35.665))


def dist_m(a, b):
    R = 6371008.8
    p1, p2 = math.radians(a[1]), math.radians(b[1])
    dp = p2 - p1
    dl = math.radians(b[0] - a[0])
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * R * math.asin(math.sqrt(h))


bd = __import__("shapely.geometry", fromlist=["shape"]).shape(
    json.load(open(os.path.join(D14, "boundary_14.geojson")))["geometry"])
official = []
for f in json.load(open(os.path.join(D14, "official_mahalle14.geojson")))["features"]:
    p = f["properties"]
    g = __import__("shapely.geometry", fromlist=["shape"]).shape(f["geometry"]).intersection(bd)
    if not g.is_empty:
        official.append({"name": p["name"], "population": p["population"] or 0,
                         "geom": g, "area_km2": g.area * M_LAT * M_LON / 1e6})

from shapely.geometry import Point, shape
from shapely.strtree import STRtree
off_tree = STRtree([o["geom"] for o in official])


def owner_of_point(lon, lat):
    pt = Point(lon, lat)
    res = off_tree.query(pt, predicate="intersects")
    if len(res):
        return official[int(res[0])]["name"]
    return None

# ---------- parse tiles ----------
nodes, ways = {}, {}
for fn in sorted(os.listdir(TILES)):
    if not fn.endswith(".osm"):
        continue
    for _ev, el in ET.iterparse(os.path.join(TILES, fn), events=("end",)):
        if el.tag == "node":
            nodes[el.get("id")] = (float(el.get("lon")), float(el.get("lat")),
                                   {c.get("k"): c.get("v") for c in el.findall("tag")})
            el.clear()
        elif el.tag == "way":
            ways[el.get("id")] = ([n.get("ref") for n in el.findall("nd")],
                                  {c.get("k"): c.get("v") for c in el.findall("tag")})
            el.clear()

SPORTS = {"pitch", "sports_centre", "stadium", "fitness_centre", "sports_hall", "track"}
CULTURE = {"library", "cinema", "theatre", "community_centre", "arts_centre", "museum",
           "cultural_centre"}
RELIGIOUS_LU = {"religious", "place_of_worship"}

# accumulators
sports_count = defaultdict(int)
sports_area = defaultdict(float)
culture_count = defaultdict(int)
religious_count = defaultdict(int)
cemetery_area = defaultdict(float)
religious_area = defaultdict(float)
bike_parking = defaultdict(int)
cycleway_len = defaultdict(float)
bike_lanes = defaultdict(float)

for nid, (lon, lat, t) in nodes.items():
    name = owner_of_point(lon, lat)
    if name is None:
        continue
    am = t.get("amenity", "")
    if am in CULTURE:
        culture_count[name] += 1
    if am == "place_of_worship":
        religious_count[name] += 1
    if t.get("amenity") == "bicycle_parking":
        bike_parking[name] += 1
    if t.get("leisure") in SPORTS:
        sports_count[name] += 1

for wid, (nds, t) in ways.items():
    pts = [(nodes[r][0], nodes[r][1]) for r in nds if r in nodes]
    if len(pts) < 2:
        continue
    length = 0.0
    for i in range(1, len(pts)):
        length += dist_m(pts[i - 1], pts[i])
    mid = (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))
    name = owner_of_point(*mid)
    if name is None:
        continue
    # sports area from leisure polygons: rough via bounding box area? Use way area not computed.
    # Count sports ways
    if t.get("leisure") in SPORTS:
        sports_count[name] += 1
    if t.get("leisure") == "park" and t.get("name", "").find("ورزش") >= 0:
        pass
    # cycleway
    if t.get("highway") == "cycleway" or t.get("bicycle") in ("designated", "yes"):
        cycleway_len[name] += length
    if "cycleway" in t:
        cycleway_len[name] += length * 0.5
    # landuse
    if t.get("landuse") == "cemetery":
        # area approximation: shoelace in degrees -> m2
        xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
        area = 0.0
        for i in range(len(pts)):
            j = (i + 1) % len(pts)
            area += xs[i] * ys[j] - xs[j] * ys[i]
        area = abs(area) / 2 * M_LON * M_LAT
        cemetery_area[name] += area
    if t.get("landuse") in RELIGIOUS_LU or t.get("amenity") == "place_of_worship":
        xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
        area = 0.0
        for i in range(len(pts)):
            j = (i + 1) % len(pts)
            area += xs[i] * ys[j] - xs[j] * ys[i]
        area = abs(area) / 2 * M_LON * M_LAT
        religious_area[name] += area

# sports area from landuse leisure polygons? Use landuse geojson
luse = json.load(open(os.path.join(OUT, "region14_landuse.geojson")))
for f in luse["features"]:
    p = f["properties"]
    if p.get("leisure") in SPORTS or p.get("sport"):
        g = shape(f["geometry"]).intersection(bd)
        if g.is_empty:
            continue
        # centroid owner
        c = g.centroid
        name = owner_of_point(c.x, c.y)
        if name:
            sports_area[name] += g.area * M_LAT * M_LON

# ---------- POIs for business diversity ----------
pois = list(csv.DictReader(open(os.path.join(OUT, "region14_pois.csv"), encoding="utf-8-sig")))
biz_cats = defaultdict(Counter)
pois_total = defaultdict(int)
pois_uncat = defaultdict(int)
for r in pois:
    try:
        lon, lat = float(r["lon"]), float(r["lat"])
    except (ValueError, TypeError):
        continue
    name = owner_of_point(lon, lat)
    if name is None:
        continue
    pois_total[name] += 1
    cat = r.get("category_raw") or r.get("category") or ""
    if not cat or cat in ("", "unknown", "other"):
        pois_uncat[name] += 1
    else:
        biz_cats[name][cat] += 1

# ---------- OSM completeness vs Microsoft ----------
brows = list(csv.DictReader(open(os.path.join(OUT, "region14_buildings_merged.csv"),
                                encoding="utf-8-sig")))
osm_bcount = defaultdict(int)
osm_barea = defaultdict(float)
ms_bcount = defaultdict(int)
ms_barea = defaultdict(float)
for r in brows:
    try:
        lon, lat = float(r["lon"]), float(r["lat"])
    except (ValueError, TypeError):
        continue
    name = owner_of_point(lon, lat)
    if name is None:
        continue
    area = float(r.get("area_m2") or 0)
    src = r.get("source", "")
    if "osm" in src.lower() or src == "osm":
        osm_bcount[name] += 1
        osm_barea[name] += area
    else:
        ms_bcount[name] += 1
        ms_barea[name] += area

# rows
rows = []
for o in sorted(official, key=lambda x: -x["population"]):
    name = o["name"]
    # business diversity: 1 - HHI
    cats = biz_cats[name]
    total_b = sum(cats.values()) or 1
    hhi = sum((v / total_b) ** 2 for v in cats.values()) if cats else 1.0
    diversity = 1 - hhi
    # OSM completeness ratio (osm buildings / microsoft buildings)
    completeness = (osm_bcount[name] / (osm_bcount[name] + ms_bcount[name])
                    if (osm_bcount[name] + ms_bcount[name]) else 0)
    rows.append({
        "mahalle": name,
        "area_km2": round(o["area_km2"], 3),
        "population": o["population"],
        "sports_facilities": int(sports_count[name]),
        "sports_area_m2": round(sports_area[name]),
        "sports_per_1000": round(sports_count[name] / o["population"] * 1000, 2) if o["population"] else 0,
        "culture_venues": int(culture_count[name]),
        "culture_per_10000": round(culture_count[name] / o["population"] * 10000, 2) if o["population"] else 0,
        "religious_sites": int(religious_count[name]),
        "religious_area_m2": round(religious_area[name]),
        "cemetery_area_m2": round(cemetery_area[name]),
        "cemetery_share_pct": round(cemetery_area[name] / (o["area_km2"] * 1e6) * 100, 2) if o["area_km2"] else 0,
        "bike_parking": int(bike_parking[name]),
        "cycleway_km": round(cycleway_len[name] / 1000, 3),
        "businesses_count": int(sum(cats.values())),
        "business_categories": int(len(cats)),
        "business_diversity_1_minus_hhi": round(diversity, 3),
        "pois_total": int(pois_total[name]),
        "pois_uncategorized_pct": round(pois_uncat[name] / pois_total[name] * 100, 1) if pois_total[name] else 0,
        "osm_buildings": int(osm_bcount[name]),
        "ms_buildings": int(ms_bcount[name]),
        "osm_completeness_ratio": round(completeness, 3),
    })

with open(os.path.join(OUT, "region14_quality.csv"), "w", newline="",
          encoding="utf-8-sig") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
    w.writeheader()
    w.writerows(rows)

summary = {
    "official_mahalle": len(rows),
    "population": sum(r["population"] for r in rows),
    "sports_total": sum(r["sports_facilities"] for r in rows),
    "culture_total": sum(r["culture_venues"] for r in rows),
    "religious_total": sum(r["religious_sites"] for r in rows),
    "cemetery_area_m2_total": sum(r["cemetery_area_m2"] for r in rows),
    "cycleway_km_total": round(sum(r["cycleway_km"] for r in rows), 2),
    "bike_parking_total": sum(r["bike_parking"] for r in rows),
    "businesses_total": sum(r["businesses_count"] for r in rows),
    "osm_completeness_district": round(sum(r["osm_buildings"] for r in rows) /
                                       (sum(r["osm_buildings"] for r in rows) +
                                        sum(r["ms_buildings"] for r in rows)), 3),
    "worst_osm_coverage": sorted(rows, key=lambda r: r["osm_completeness_ratio"])[:5],
    "most_diverse_business": sorted(rows, key=lambda r: -r["business_diversity_1_minus_hhi"])[:5],
    "note": ("Sports/culture counts from OSM tags (sparse). Cemetery/religious area "
             "from landuse polygons. Business diversity = 1 - HHI of POI categories. "
             "OSM completeness = OSM buildings / (OSM + Microsoft) buildings."),
}
json.dump(summary, open(os.path.join(OUT, "quality14.json"), "w"),
          ensure_ascii=False, indent=1)
print(json.dumps({k: v for k, v in summary.items()
                  if k not in ("worst_osm_coverage", "most_diverse_business")},
                 ensure_ascii=False, indent=1))
for r in rows[:6]:
    print(r["mahalle"], r["sports_facilities"], r["culture_venues"],
          r["business_diversity_1_minus_hhi"], r["osm_completeness_ratio"])
