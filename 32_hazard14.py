"""Hazard, seismic, flood proxy and emergency access per official mahalle: District 14.

Computes distance to the nearest active fault (GEM global active faults, EMME
catalogue), a flood-risk proxy from an Open-Meteo elevation grid (slope + low
elevation), nearest fire-station and police distance from each mahalle centre,
and assembly-area (large open green) capacity. Hospital/clinic counts come from
OSM.

Output:
  out14/region14_hazard.csv   one row per official mahalle
  out14/hazard14.json         district totals and notes
"""
import csv
import json
import math
import os
import time
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict

import numpy as np
import requests
from shapely.geometry import Point, shape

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

from shapely.strtree import STRtree
off_tree = STRtree([o["geom"] for o in official])


def owner_of_point(lon, lat):
    pt = Point(lon, lat)
    res = off_tree.query(pt, predicate="intersects")
    if len(res):
        return official[int(res[0])]["name"]
    return None

# ---------- OSM nodes ----------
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

fire_pts = []
police_pts = []
hosp_pts = []
for nid, (lon, lat, t) in nodes.items():
    am = t.get("amenity", "")
    if am == "fire_station":
        fire_pts.append((lon, lat))
    elif am == "police":
        police_pts.append((lon, lat))
    elif am in ("hospital", "clinic", "doctors"):
        hosp_pts.append((lon, lat, am))

# ---------- faults ----------
gem = json.load(open(os.path.join(D14, "faults", "gem_active_faults.geojson")))
fault_lines = []
for f in gem["features"]:
    if "EMME" not in str(f["properties"].get("catalog_name", "")):
        continue
    g = f["geometry"]
    coords = []
    if g["type"] == "LineString":
        coords = [g["coordinates"]]
    elif g["type"] == "MultiLineString":
        coords = g["coordinates"]
    for line in coords:
        # keep only those near Tehran
        if any(dist_m((c[0], c[1]), (51.48, 35.66)) < 200000 for c in line):
            fault_lines.append(line)

# distance from a point (lon,lat) to a fault polyline (metres, approx)
def point_to_fault_m(lon, lat):
    best = 1e18
    for line in fault_lines:
        for i in range(len(line) - 1):
            # segment endpoints
            a = line[i]; b = line[i + 1]
            # project point onto segment in lon/lat, then convert
            # simple: distance to endpoints and to projection
            # use haversine to endpoints
            da = dist_m((lon, lat), (a[0], a[1]))
            db = dist_m((lon, lat), (b[0], b[1]))
            # approximate perpendicular distance via area
            # convert to local metres
            ax = (a[0] - lon) * M_LON
            ay = (a[1] - lat) * M_LAT
            bx = (b[0] - lon) * M_LON
            by = (b[1] - lat) * M_LAT
            # distance from origin to segment ab
            ab2 = (bx - ax) ** 2 + (by - ay) ** 2
            if ab2 == 0:
                d = math.hypot(ax, ay)
            else:
                t = -(ax * (bx - ax) + ay * (by - ay)) / ab2
                t = max(0, min(1, t))
                px = ax + t * (bx - ax)
                py = ay + t * (by - ay)
                d = math.hypot(px, py)
            if d < best:
                best = d
    return best

# ---------- elevation grid ----------
cache = os.path.join(D14, "elevation_grid.json")
if os.path.exists(cache):
    elev = json.load(open(cache))
else:
    # sample grid (coarser to stay within API limits)
    lats = [round(35.64 + i * 0.002, 4) for i in range(31)]
    lons = [round(51.44 + j * 0.002, 4) for j in range(46)]
    pts = []
    for la in lats:
        for lo in lons:
            pts.append((la, lo))
    # fetch in batches
    elev_map = {}
    batch = 60
    for k in range(0, len(pts), batch):
        chunk = pts[k:k + batch]
        la_list = [p[0] for p in chunk]
        lo_list = [p[1] for p in chunk]
        for attempt in range(3):
            try:
                r = requests.get("https://api.open-meteo.com/v1/elevation",
                                 params={"latitude": la_list, "longitude": lo_list}, timeout=60)
                data = r.json()["elevation"]
                for p, e in zip(chunk, data):
                    elev_map[f"{p[0]},{p[1]}"] = e
                break
            except Exception as ex:
                print("batch err", ex, k, "attempt", attempt)
                time.sleep(5)
        time.sleep(2.0)
    elev = {"lats": lats, "lons": lons, "values": elev_map}
    json.dump(elev, open(cache, "w"))

lats = elev["lats"]
lons = elev["lons"]
ev = elev["values"]

# build 2D array
E = np.full((len(lats), len(lons)), np.nan)
for i, la in enumerate(lats):
    for j, lo in enumerate(lons):
        E[i, j] = ev.get(f"{la},{lo}", np.nan)

# slope (degrees) via gradient
# metres per pixel
dy = 0.002 * M_LAT
dx = 0.002 * M_LON
E_filled = np.where(np.isnan(E), np.nanmedian(E), E)
grad_y, grad_x = np.gradient(E_filled, dy, dx)
slope_deg = np.degrees(np.arctan(np.sqrt(grad_x ** 2 + grad_y ** 2)))

# per-mahalle aggregation of elevation/slope (cells whose centre in mahalle & inside boundary)
mah_elev = defaultdict(list)
mah_slope = defaultdict(list)
mah_lowflat = defaultdict(int)  # count cells with slope<2 and elev in bottom quartile
all_elevs = [ev[k] for k in ev if not (isinstance(ev[k], float) and math.isnan(ev[k]))]
q25 = np.nanpercentile(E, 25)
for i, la in enumerate(lats):
    for j, lo in enumerate(lons):
        if math.isnan(E[i, j]):
            continue
        if not bd.contains(Point(lo, la)):
            continue
        name = owner_of_point(lo, la)
        if name is None:
            continue
        mah_elev[name].append(E[i, j])
        mah_slope[name].append(slope_deg[i, j])
        if slope_deg[i, j] < 2.0 and E[i, j] <= q25:
            mah_lowflat[name] += 1

# green polys
import json as _j
luse = _j.load(open(os.path.join(OUT, "region14_landuse.geojson")))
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
# assembly: greens > 0.5 ha
assembly_polys = [g for g in green_polys if g.area * M_LAT * M_LON >= 5000]

# rows
rows = []
for o in sorted(official, key=lambda x: -x["population"]):
    name = o["name"]
    rp = o["geom"].representative_point()
    # nearest fault
    nfd = point_to_fault_m(rp.x, rp.y)
    # faults within 5 km (by centroid distance)
    faults_near = 0
    for line in fault_lines:
        # min distance from centroid to this fault
        d = 1e18
        for i in range(len(line) - 1):
            a = line[i]; b = line[i + 1]
            ax = (a[0] - rp.x) * M_LON; ay = (a[1] - rp.y) * M_LAT
            bx = (b[0] - rp.x) * M_LON; by = (b[1] - rp.y) * M_LAT
            ab2 = (bx - ax) ** 2 + (by - ay) ** 2
            if ab2 == 0:
                dd = math.hypot(ax, ay)
            else:
                t = -(ax * (bx - ax) + ay * (by - ay)) / ab2
                t = max(0, min(1, t))
                px = ax + t * (bx - ax); py = ay + t * (by - ay)
                dd = math.hypot(px, py)
            if dd < d:
                d = dd
        if d <= 5000:
            faults_near += 1

    # nearest fire/police
    def nearest(pts):
        best = None
        for (lon, lat) in pts:
            d = dist_m((rp.x, rp.y), (lon, lat))
            if best is None or d < best:
                best = d
        return best
    nfire = nearest(fire_pts)
    npolice = nearest(police_pts)
    # clinics/hospitals in mahalle
    clinics = sum(1 for (lon, lat, am) in hosp_pts if owner_of_point(lon, lat) == name)
    hospitals = sum(1 for (lon, lat, am) in hosp_pts if am == "hospital" and owner_of_point(lon, lat) == name)

    # assembly areas in mahalle
    assem_count = 0
    assem_area = 0.0
    for g in assembly_polys:
        gc = g.centroid
        if o["geom"].contains(Point(gc.x, gc.y)):
            assem_count += 1
            assem_area += g.area * M_LAT * M_LON

    evs = mah_elev[name]
    sls = mah_slope[name]
    mean_elev = float(np.mean(evs)) if evs else float("nan")
    min_elev = float(np.min(evs)) if evs else float("nan")
    mean_slope = float(np.mean(sls)) if sls else float("nan")
    lowflat = mah_lowflat[name]
    # flood proxy: low elevation + flat; normalize by cell count
    ncells = len(evs) or 1
    flood_proxy = (lowflat / ncells * 100)

    rows.append({
        "mahalle": name,
        "area_km2": round(o["area_km2"], 3),
        "population": o["population"],
        "nearest_fault_m": round(nfd) if nfd != 1e18 else "",
        "faults_within_5km": faults_near,
        "fault_lines_total_district": len(fault_lines),
        "mean_elevation_m": round(mean_elev, 1),
        "min_elevation_m": round(min_elev, 1),
        "mean_slope_deg": round(mean_slope, 2),
        "low_flat_cells_pct": round(flood_proxy, 1),
        "flood_risk_proxy": round(flood_proxy, 1),
        "nearest_fire_station_m": round(nfire) if nfire is not None else "",
        "nearest_police_m": round(npolice) if npolice is not None else "",
        "fire_stations_district": len(fire_pts),
        "police_stations_district": len(police_pts),
        "clinics_hospitals_count": clinics,
        "hospitals_count": hospitals,
        "assembly_areas_count": assem_count,
        "assembly_area_m2": round(assem_area),
    })

with open(os.path.join(OUT, "region14_hazard.csv"), "w", newline="",
          encoding="utf-8-sig") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
    w.writeheader()
    w.writerows(rows)

summary = {
    "official_mahalle": len(rows),
    "population": sum(r["population"] for r in rows),
    "fault_lines_district": len(fault_lines),
    "nearest_fault_range_m": [min(r["nearest_fault_m"] for r in rows if r["nearest_fault_m"] != ""),
                              max(r["nearest_fault_m"] for r in rows if r["nearest_fault_m"] != "")],
    "fire_stations_district": len(fire_pts),
    "police_stations_district": len(police_pts),
    "assembly_areas_district": sum(r["assembly_areas_count"] for r in rows),
    "worst_flood": sorted(rows, key=lambda r: -r["flood_risk_proxy"])[:5],
    "closest_fault": sorted(rows, key=lambda r: r["nearest_fault_m"] if r["nearest_fault_m"] != "" else 1e9)[:5],
    "farthest_fire": sorted(rows, key=lambda r: -(r["nearest_fire_station_m"] if r["nearest_fire_station_m"] != "" else 0))[:5],
    "note": ("Faults from GEM global active faults (EMME catalogue) - open data. "
             "Flood risk is a proxy from Open-Meteo elevation (slope + low elevation), "
             "not a hydrological model. Fire/police distances are straight-line from "
             "mahalle centre to the nearest OSM station. Hospital beds are not tagged "
             "in OSM for this district (count only)."),
}
json.dump(summary, open(os.path.join(OUT, "hazard14.json"), "w"),
          ensure_ascii=False, indent=1)
print(json.dumps({k: v for k, v in summary.items()
                  if k not in ("worst_flood", "closest_fault", "farthest_fire")},
                 ensure_ascii=False, indent=1))
for r in rows[:6]:
    print(r["mahalle"], r["nearest_fault_m"], r["flood_risk_proxy"],
          r["nearest_fire_station_m"], r["assembly_areas_count"])
