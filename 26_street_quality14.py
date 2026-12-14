"""Street quality and micro-infrastructure per official mahalle: District 14.

Extracts the OSM keys that were already counted but never assigned to a
mahalle: surface, lit, sidewalk, oneway, maxspeed, width, noexit, power,
crossing, plus road density, intersection density and street furniture.
Every length is the sum of the walkable/drivable way segments whose midpoint
falls inside the official mahalle, so a segment that crosses a boundary is
assigned as a whole (an approximation, stated in the JSON).

Output:
  out14/region14_street_quality.csv   one row per official mahalle
  out14/street_quality14.json         district totals and notes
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
LAT0, LON0 = 35.66, 51.48


def dist_m(a, b):
    R = 6371008.8
    p1, p2 = math.radians(a[1]), math.radians(b[1])
    dp = p2 - p1
    dl = math.radians(b[0] - a[0])
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * R * math.asin(math.sqrt(h))


bd = None
import json as _j
bd = __import__("shapely.geometry", fromlist=["shape"]).shape(
    _j.load(open(os.path.join(D14, "boundary_14.geojson")))["geometry"])

official = []
for f in _j.load(open(os.path.join(D14, "official_mahalle14.geojson")))["features"]:
    p = f["properties"]
    g = __import__("shapely.geometry", fromlist=["shape"]).shape(f["geometry"]).intersection(bd)
    if not g.is_empty:
        official.append({"name": p["name"], "population": p["population"] or 0,
                         "geom": g, "area_km2": g.area * M_LAT * M_LON / 1e6})

# ---------- parse OSM tiles ----------
nodes = {}
ways = {}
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

# junction use count
use = Counter()
walkable_hw = {"footway", "path", "pedestrian", "steps", "living_street", "residential",
               "service", "unclassified", "tertiary", "tertiary_link", "secondary",
               "secondary_link", "primary", "primary_link", "trunk", "trunk_link"}
motor_hw = {"motorway", "motorway_link", "trunk", "trunk_link", "primary", "primary_link",
            "secondary", "secondary_link", "tertiary", "tertiary_link", "unclassified",
            "residential", "living_street", "service"}

# per-mahalle accumulators
acc = {o["name"]: defaultdict(float) for o in official}
counts = {o["name"]: Counter() for o in official}


def owner_of_point(lon, lat):
    pt = __import__("shapely.geometry", fromlist=["Point"]).Point(lon, lat)
    for o in official:
        if o["geom"].contains(pt):
            return o["name"]
    return None


# nodes: junctions, noexit, power towers/poles, crossings maybe in furniture
node_use = Counter()
for nid, (lon, lat, t) in nodes.items():
    pass
# compute use counts
for wid, (nds, t) in ways.items():
    if t.get("highway"):
        for r in nds:
            if r in nodes:
                node_use[r] += 1

# process node features
for nid, (lon, lat, t) in nodes.items():
    name = owner_of_point(lon, lat)
    if name is None:
        continue
    if t.get("noexit"):
        counts[name]["noexit_nodes"] += 1
    if t.get("power") in ("tower", "pole", "portal"):
        counts[name]["power_towers"] += 1
    if t.get("highway") == "crossing" or t.get("crossing"):
        counts[name]["crossings"] += 1
    if t.get("amenity") == "bench" or t.get("leisure") == "bench":
        counts[name]["benches"] += 1
    if t.get("amenity") == "drinking_water":
        counts[name]["water_points"] += 1
    if t.get("highway") == "traffic_signals":
        counts[name]["signals"] += 1

# process way features
for wid, (nds, t) in ways.items():
    hw = t.get("highway")
    pts = [(nodes[r][0], nodes[r][1]) for r in nds if r in nodes]
    if len(pts) < 2:
        continue
    # length in metres
    length = 0.0
    for i in range(1, len(pts)):
        length += dist_m(pts[i - 1], pts[i])
    if length <= 0:
        continue
    mid = (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))
    name = owner_of_point(*mid)
    if name is None:
        continue

    if hw:
        acc[name]["road_length_m"] += length
        acc[name]["road_count"] += 1
        if hw in ("footway", "path", "pedestrian", "steps"):
            acc[name]["footway_length_m"] += length
        surface = t.get("surface", "")
        if surface:
            acc[name]["surface_known_length_m"] += length
            if surface == "asphalt":
                acc[name]["asphalt_length_m"] += length
            if surface in ("unpaved", "dirt", "ground", "sand", "grass", "mud", "earth"):
                acc[name]["unpaved_length_m"] += length
        if t.get("lit") == "yes":
            acc[name]["lit_length_m"] += length
        if t.get("sidewalk") in ("both", "left", "right", "yes"):
            acc[name]["sidewalk_length_m"] += length
        if t.get("oneway") in ("yes", "1", "-1"):
            acc[name]["oneway_length_m"] += length
        ms = t.get("maxspeed", "")
        if ms:
            acc[name]["maxspeed_known_length_m"] += length
            try:
                if float(ms) <= 30:
                    acc[name]["maxspeed_30_length_m"] += length
            except ValueError:
                if ms == "30":
                    acc[name]["maxspeed_30_length_m"] += length
        lanes = t.get("lanes", "")
        if lanes:
            try:
                acc[name]["lanes_sum"] += float(lanes) * length
                acc[name]["lanes_known_length_m"] += length
            except ValueError:
                pass
        width = t.get("width", "")
        if width:
            acc[name]["width_known_length_m"] += length
            try:
                acc[name]["width_sum"] += float(width) * length
            except ValueError:
                pass
        if t.get("noexit"):
            counts[name]["noexit_ways"] += 1
        # intersections count handled separately below

    # power lines
    pw = t.get("power")
    if pw == "line":
        acc[name]["power_line_length_m"] += length
    if pw == "substation":
        counts[name]["power_substations"] += 1

# intersection count: nodes with use>=2 inside mahalle
for nid, (lon, lat, t) in nodes.items():
    name = owner_of_point(lon, lat)
    if name is None:
        continue
    if node_use.get(nid, 0) >= 2:
        counts[name]["intersections"] += 1

# furniture from CSV (already has kind/lat/lon)
furn = list(csv.DictReader(open(os.path.join(OUT, "region14_furniture.csv"),
                               encoding="utf-8-sig")))
for r in furn:
    try:
        lon, lat = float(r["lon"]), float(r["lat"])
    except (ValueError, TypeError):
        continue
    name = owner_of_point(lon, lat)
    if name is None:
        continue
    kind = r.get("code") or r.get("kind") or ""
    if kind == "crossing":
        counts[name]["crossings"] += 1
    elif kind == "signal":
        counts[name]["signals"] += 1
    elif kind == "benches":
        counts[name]["benches"] += 1
    elif kind == "water":
        counts[name]["water_points"] += 1
    elif kind == "pylon":
        counts[name]["power_towers"] += 1
    elif kind == "water_tower":
        counts[name]["water_towers"] += 1
    elif kind == "lamp":
        counts[name]["street_lamps"] += 1
    elif kind == "bike":
        counts[name]["bike_parking"] += 1

# build rows
rows = []
for o in sorted(official, key=lambda x: -x["population"]):
    name = o["name"]
    a = acc[name]
    c = counts[name]
    rl = a["road_length_m"] or 0.0
    area = o["area_km2"]
    rows.append({
        "mahalle": name,
        "area_km2": round(area, 3),
        "population": o["population"],
        "roads_count": int(a["road_count"]),
        "road_length_km": round(rl / 1000, 3),
        "road_density_km_per_km2": round(rl / 1000 / area, 2) if area else 0,
        "road_density_km_per_10k": round(rl / 1000 / o["population"] * 10000, 2) if o["population"] else "",
        "footway_length_km": round(a["footway_length_m"] / 1000, 3),
        "footway_share_pct": round(a["footway_length_m"] / rl * 100, 1) if rl else 0,
        "intersections": int(c["intersections"]),
        "intersections_per_km2": round(c["intersections"] / area, 1) if area else 0,
        "noexit_nodes": int(c["noexit_nodes"]),
        "noexit_ways": int(c["noexit_ways"]),
        "noexit_total": int(c["noexit_nodes"] + c["noexit_ways"]),
        "noexit_per_km2": round((c["noexit_nodes"] + c["noexit_ways"]) / area, 2) if area else 0,
        "surface_known_pct": round(a["surface_known_length_m"] / rl * 100, 1) if rl else 0,
        "asphalt_pct_of_known": round(a["asphalt_length_m"] / a["surface_known_length_m"] * 100, 1)
        if a["surface_known_length_m"] else "",
        "asphalt_length_km": round(a["asphalt_length_m"] / 1000, 3),
        "unpaved_length_km": round(a["unpaved_length_m"] / 1000, 3),
        "lit_length_km": round(a["lit_length_m"] / 1000, 3),
        "lit_pct_of_road": round(a["lit_length_m"] / rl * 100, 1) if rl else 0,
        "sidewalk_length_km": round(a["sidewalk_length_m"] / 1000, 3),
        "sidewalk_pct_of_road": round(a["sidewalk_length_m"] / rl * 100, 1) if rl else 0,
        "oneway_length_km": round(a["oneway_length_m"] / 1000, 3),
        "oneway_pct_of_road": round(a["oneway_length_m"] / rl * 100, 1) if rl else 0,
        "maxspeed_known_pct": round(a["maxspeed_known_length_m"] / rl * 100, 1) if rl else 0,
        "maxspeed_30_length_km": round(a["maxspeed_30_length_m"] / 1000, 3),
        "maxspeed_30_pct_of_road": round(a["maxspeed_30_length_m"] / rl * 100, 1) if rl else 0,
        "lanes_known_pct": round(a["lanes_known_length_m"] / rl * 100, 1) if rl else 0,
        "mean_lanes": round(a["lanes_sum"] / a["lanes_known_length_m"], 2)
        if a["lanes_known_length_m"] else "",
        "width_known_pct": round(a["width_known_length_m"] / rl * 100, 1) if rl else 0,
        "mean_width_m": round(a["width_sum"] / a["width_known_length_m"], 2)
        if a["width_known_length_m"] else "",
        "crossings": int(c["crossings"]),
        "crossings_per_km": round(c["crossings"] / (rl / 1000), 2) if rl else 0,
        "signals": int(c["signals"]),
        "benches": int(c["benches"]),
        "water_points": int(c["water_points"]),
        "street_lamps": int(c["street_lamps"]),
        "bike_parking": int(c["bike_parking"]),
        "power_towers": int(c["power_towers"]),
        "power_substations": int(c["power_substations"]),
        "power_line_km": round(a["power_line_length_m"] / 1000, 3),
        "water_towers": int(c["water_towers"]),
    })

with open(os.path.join(OUT, "region14_street_quality.csv"), "w", newline="",
          encoding="utf-8-sig") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
    w.writeheader()
    w.writerows(rows)

# district summary
tot_len = sum(r["road_length_km"] for r in rows) * 1000  # metres
summary = {
    "official_mahalle": len(rows),
    "road_length_km": round(sum(r["road_length_km"] for r in rows), 2),
    "road_density_km_per_km2": round(sum(r["road_length_km"] for r in rows) /
                                     sum(r["area_km2"] for r in rows), 2),
    "footway_share_pct": round(sum(r["footway_length_km"] for r in rows) /
                              sum(r["road_length_km"] for r in rows) * 100, 1),
    "surface_known_pct": round(sum(a["surface_known_length_m"] for a in acc.values()) /
                              max(1, sum(a["road_length_m"] for a in acc.values())) * 100, 1),
    "lit_pct_of_road": round(sum(a["lit_length_m"] for a in acc.values()) /
                             max(1, sum(a["road_length_m"] for a in acc.values())) * 100, 1),
    "sidewalk_pct_of_road": round(sum(a["sidewalk_length_m"] for a in acc.values()) /
                                  max(1, sum(a["road_length_m"] for a in acc.values())) * 100, 1),
    "oneway_pct_of_road": round(sum(a["oneway_length_m"] for a in acc.values()) /
                                max(1, sum(a["road_length_m"] for a in acc.values())) * 100, 1),
    "maxspeed_30_pct_of_road": round(sum(a["maxspeed_30_length_m"] for a in acc.values()) /
                                     max(1, sum(a["road_length_m"] for a in acc.values())) * 100, 1),
    "intersections_total": sum(r["intersections"] for r in rows),
    "noexit_total": sum(r["noexit_total"] for r in rows),
    "crossings_total": sum(r["crossings"] for r in rows),
    "power_towers_total": sum(r["power_towers"] for r in rows),
    "power_substations_total": sum(r["power_substations"] for r in rows),
    "power_line_km": round(sum(r["power_line_km"] for r in rows), 2),
    "worst_lit": sorted(rows, key=lambda r: r["lit_pct_of_road"])[:5],
    "worst_sidewalk": sorted(rows, key=lambda r: r["sidewalk_pct_of_road"])[:5],
    "note": ("Lengths are assigned by segment midpoint, so a way crossing a "
             "mahalle boundary is counted in one mahalle. Width is tagged on "
             "only a handful of ways; use lanes as a proxy where width is empty."),
}
json.dump(summary, open(os.path.join(OUT, "street_quality14.json"), "w"),
          ensure_ascii=False, indent=1)
print(json.dumps({k: v for k, v in summary.items()
                  if k not in ("worst_lit", "worst_sidewalk")}, ensure_ascii=False, indent=1))
for r in rows[:6]:
    print(r["mahalle"], r["road_length_km"], r["lit_pct_of_road"],
          r["sidewalk_pct_of_road"], r["oneway_pct_of_road"])
