"""Environment, permeability, noise model and heat proxy per official mahalle: District 14.

Uses the ESA WorldCover 2021 raster already in data14/raster/ to classify
each 10 m pixel inside the district as permeable / built-up / water / vegetation,
assigns pixels to the official mahalle that holds their centre, and reports
shares. A traffic-noise proxy is built from the lanes and maxspeed tags on OSM
ways (a model, not a measurement). A heat-risk proxy combines the built-up
fraction, building density and the inverse of permeability. Street trees are
counted from OSM. Distance to the nearest green space larger than 1 ha is
reported per mahalle.

Output:
  out14/region14_environment.csv  one row per official mahalle
  out14/environment14.json        district totals and notes
"""
import csv
import json
import math
import os
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict

import numpy as np
import rasterio
from rasterio.windows import from_bounds
from shapely.geometry import Point, shape
from shapely.strtree import STRtree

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


bd = shape(json.load(open(os.path.join(D14, "boundary_14.geojson")))["geometry"])
official = []
for f in json.load(open(os.path.join(D14, "official_mahalle14.geojson")))["features"]:
    p = f["properties"]
    g = shape(f["geometry"]).intersection(bd)
    if not g.is_empty:
        official.append({"name": p["name"], "population": p["population"] or 0,
                         "geom": g, "area_km2": g.area * M_LAT * M_LON / 1e6})

# mahalle tree + STRtree
off_tree = STRtree([o["geom"] for o in official])
off_geoms = [o["geom"] for o in official]


def owner_of_point(lon, lat):
    pt = Point(lon, lat)
    res = off_tree.query(pt, predicate="intersects")
    if len(res):
        return official[int(res[0])]["name"]
    return None


# ---------- ESA WorldCover per mahalle ----------
raster_path = os.path.join(D14, "raster", "esa_worldcover_N33E051_2021.tif")
minx, miny, maxx, maxy = bd.bounds
with rasterio.open(raster_path) as src:
    win = from_bounds(minx, miny, maxx, maxy, src.transform)
    data = src.read(1, window=win)
    tr = src.window_transform(win)

# class sets
PERMEABLE = {10, 20, 30, 40, 60, 90, 95, 100}  # tree,shrub,grass,crop,bare,wetland,mangrove,moss
VEG = {10, 20, 30, 40, 90, 95, 100}
BUILT = {50}
WATER = {80}

# per-mahalle pixel counts
pix = {o["name"]: Counter() for o in official}
# also count outside
outside_pix = 0
rows_i, cols_i = data.shape
for i in range(rows_i):
    for j in range(cols_i):
        v = int(data[i, j])
        x0, y0 = tr * (j, i)
        x1, y1 = tr * (j + 1, i + 1)
        cx = (x0 + x1) / 2
        cy = (y0 + y1) / 2
        # check inside boundary
        pt = Point(cx, cy)
        if not bd.contains(pt):
            continue
        name = owner_of_point(cx, cy)
        if name is None:
            outside_pix += 1
            continue
        pix[name][v] += 1

# ---------- parse OSM tiles ----------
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

# street trees
tree_nodes = 0
tree_nodes_by = defaultdict(int)
for nid, (lon, lat, t) in nodes.items():
    if t.get("natural") == "tree" or t.get("man_made") == "tree":
        name = owner_of_point(lon, lat)
        if name:
            tree_nodes_by[name] += 1
            tree_nodes += 1

# traffic load for noise proxy: sum over ways of lanes*speed*length (weighted)
noise_load = defaultdict(float)
road_len = defaultdict(float)
for wid, (nds, t) in ways.items():
    hw = t.get("highway")
    if not hw:
        continue
    pts = [(nodes[r][0], nodes[r][1]) for r in nds if r in nodes]
    if len(pts) < 2:
        continue
    length = 0.0
    for i in range(1, len(pts)):
        length += dist_m(pts[i - 1], pts[i])
    if length <= 0:
        continue
    mid = (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))
    name = owner_of_point(*mid)
    if name is None:
        continue
    road_len[name] += length
    lanes = 1.0
    try:
        if t.get("lanes"):
            lanes = float(t["lanes"])
    except ValueError:
        pass
    speed = 30.0
    ms = t.get("maxspeed", "")
    try:
        if ms:
            speed = float(ms)
    except ValueError:
        if ms == "walk":
            speed = 5.0
    # weight: lanes * speed * length (proxy for traffic volume/noise)
    noise_load[name] += lanes * speed * length

# building density from merged buildings
brows = list(csv.DictReader(open(os.path.join(OUT, "region14_buildings_merged.csv"),
                                encoding="utf-8-sig")))
bcount = defaultdict(int)
for r in brows:
    try:
        lon, lat = float(r["lon"]), float(r["lat"])
    except (ValueError, TypeError):
        continue
    name = owner_of_point(lon, lat)
    if name:
        bcount[name] += 1

# green polys from landuse geojson
luse = json.load(open(os.path.join(OUT, "region14_landuse.geojson")))
GREEN_LU = {"park", "grass", "forest", "recreation_ground", "garden", "meadow",
            "village_green", "playground", "shrubbery"}
GREEN_NAT = {"wood", "scrub", "grassland", "heath"}
GREEN_LEISURE = {"park", "garden", "playground"}
green_polys = []
for f in luse["features"]:
    p = f["properties"]
    if (p.get("type") in GREEN_LU or p.get("natural") in GREEN_NAT
            or p.get("leisure") in GREEN_LEISURE):
        g = shape(f["geometry"]).intersection(bd)
        if not g.is_empty:
            green_polys.append(g)
# large greens > 1 ha
large_greens = [g for g in green_polys if g.area * M_LAT * M_LON / 1e6 * 1e6 >= 10000]
# area in m2: g.area * M_LAT * M_LON
large_greens = [g for g in green_polys if g.area * M_LAT * M_LON >= 10000]

# distance to nearest large green per mahalle
def nearest_large_green_dist_m(geom):
    rp = geom.representative_point()
    best = None
    for g in large_greens:
        # distance between mahalle centroid and green polygon (metres)
        d = g.distance(Point(rp.x, rp.y)) * M_LAT  # rough; better use projected
    # use projected coords
    best = None
    for g in large_greens:
        gm = g  # in lon/lat degrees; distance via centroid
        # approximate: degrees to metres
        ddeg = g.distance(Point(rp.x, rp.y))
        dm = ddeg * M_LAT
        if best is None or dm < best:
            best = dm
    return best

# rows
rows = []
for o in sorted(official, key=lambda x: -x["population"]):
    name = o["name"]
    c = pix[name]
    total_px = sum(c.values()) or 1
    perm_px = sum(v for k, v in c.items() if k in PERMEABLE)
    veg_px = sum(v for k, v in c.items() if k in VEG)
    built_px = sum(v for k, v in c.items() if k in BUILT)
    water_px = sum(v for k, v in c.items() if k in WATER)
    tree_px = c.get(10, 0)

    # noise proxy: load per road length, normalized later
    rl = road_len[name] or 1.0
    nload = noise_load[name]
    noise_index = nload / rl  # lanes*speed weighted avg
    # convert to a 0-100-ish scale (typical range ~ 30*1*...). Keep raw + rank later.

    bdens = bcount[name] / o["area_km2"] if o["area_km2"] else 0
    perm_pct = perm_px / total_px * 100
    built_pct = built_px / total_px * 100
    # heat proxy: combine built_pct and building density and (100-perm_pct)
    heat_proxy = (built_pct * 0.5 + (100 - perm_pct) * 0.3 + min(bdens / 500 * 100, 100) * 0.2)

    lgd = nearest_large_green_dist_m(o["geom"])
    rows.append({
        "mahalle": name,
        "area_km2": round(o["area_km2"], 3),
        "population": o["population"],
        "esa_pixels": total_px,
        "permeable_pct": round(perm_pct, 1),
        "vegetation_pct": round(veg_px / total_px * 100, 1),
        "tree_cover_pct": round(tree_px / total_px * 100, 1),
        "built_up_pct": round(built_pct, 1),
        "water_pct": round(water_px / total_px * 100, 1),
        "buildings_per_km2": round(bdens, 1),
        "street_trees_osm": int(tree_nodes_by[name]),
        "noise_load_index": round(noise_index, 1),
        "heat_risk_proxy": round(heat_proxy, 1),
        "nearest_large_green_m": round(lgd) if lgd is not None else "",
        "large_green_count_district": len(large_greens),
    })

# normalize noise index to 0-100 across mahalles
vals = [r["noise_load_index"] for r in rows]
lo, hi = min(vals), max(vals)
for r in rows:
    r["noise_proxy_0_100"] = round((r["noise_load_index"] - lo) / (hi - lo) * 100, 1) if hi > lo else 50.0

with open(os.path.join(OUT, "region14_environment.csv"), "w", newline="",
          encoding="utf-8-sig") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
    w.writeheader()
    w.writerows(rows)

# district summary
total_px_all = sum(r["esa_pixels"] for r in rows)
summary = {
    "official_mahalle": len(rows),
    "population": sum(r["population"] for r in rows),
    "esa_pixels_in_district": total_px_all,
    "pixel_size_m": 10,
    "permeable_pct_district": round(sum(r["permeable_pct"] * r["esa_pixels"] for r in rows) / total_px_all, 1),
    "vegetation_pct_district": round(sum(r["vegetation_pct"] * r["esa_pixels"] for r in rows) / total_px_all, 1),
    "built_up_pct_district": round(sum(r["built_up_pct"] * r["esa_pixels"] for r in rows) / total_px_all, 1),
    "street_trees_osm_total": tree_nodes,
    "large_green_count_district": len(large_greens),
    "worst_heat": sorted(rows, key=lambda r: -r["heat_risk_proxy"])[:5],
    "worst_noise": sorted(rows, key=lambda r: -r["noise_proxy_0_100"])[:5],
    "least_permeable": sorted(rows, key=lambda r: r["permeable_pct"])[:5],
    "note": ("Permeability, vegetation and built-up shares come from ESA WorldCover 2021 (10 m). "
             "Noise is a proxy model from OSM lanes*maxspeed*length, not a measurement. "
             "Heat risk is a proxy from built-up fraction, permeability and building density. "
             "Air quality (NO2/PM2.5) is NOT included: it needs CAMS/OpenAQ data with an API key. "
             "Street trees from OSM are very sparse in District 14 (only a few tagged)."),
}
json.dump(summary, open(os.path.join(OUT, "environment14.json"), "w"),
          ensure_ascii=False, indent=1)
print(json.dumps({k: v for k, v in summary.items()
                  if k not in ("worst_heat", "worst_noise", "least_permeable")},
                 ensure_ascii=False, indent=1))
for r in rows[:6]:
    print(r["mahalle"], r["permeable_pct"], r["built_up_pct"], r["heat_risk_proxy"],
          r["noise_proxy_0_100"])
