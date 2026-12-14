"""Service census and gap analysis for the 21 official mahalles of District 14.

For seven services it counts the facilities, gives the rate per 10,000 people,
the distance from the mahalle centre to the nearest one, and — using the 100 m
population grid from 24_population_grid14.py — how many residents live farther
than the access radius. That last number is the real gap: people, not metres.

The access radius is a common planning value, not a Tehran-specific standard.
Two benchmarks are official and are used as such:
  * green space: 10 m2 per person (Tehran Comprehensive Plan)
  * public transport: a stop within 350 m (Tehran 4th development programme)
For the other services the script compares each mahalle with the district rate,
because no official "one facility per N people" rule exists.

Output:
  out14/region14_services.csv   one row per official mahalle
  out14/services14.json         district totals, gaps, notes
"""
import csv
import json
import math
import os
from collections import defaultdict

from shapely.geometry import Point, shape
from shapely.ops import transform, unary_union

BASE = os.path.dirname(os.path.abspath(__file__))
D14 = os.path.join(BASE, "data14")
OUT = os.path.join(BASE, "out14")
M_LAT = 111320.0
M_LON = 111320.0 * math.cos(math.radians(35.665))
LAT0, LON0 = 35.66, 51.48
GREEN_STANDARD = 10.0

SERVICES = {
    "school": ("مدرسه", {"school"}, 600),
    "health": ("درمانگاه و داروخانه", {"clinic", "hospital", "doctors",
                                       "pharmacy", "laboratory"}, 800),
    "bakery": ("نانوایی", {"bakery"}, 500),
    "daily": ("خرید روزانه", {"supermarket", "greengrocer", "convenience",
                              "butcher", "marketplace"}, 500),
    "park": ("پارک", set(), 300),
    "transit": ("ایستگاه حمل‌ونقل", set(), 350),
}


def proj(x, y):
    return ((x - LON0) * M_LON, (y - LAT0) * M_LAT)


def dist_m(a, b):
    R = 6371008.8
    p1, p2 = math.radians(a[1]), math.radians(b[1])
    dp = p2 - p1
    dl = math.radians(b[0] - a[0])
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * R * math.asin(math.sqrt(h))


bd = shape(json.load(open(os.path.join(D14, "boundary_14.geojson")))["geometry"])
pois = list(csv.DictReader(open(os.path.join(OUT, "region14_pois.csv"),
                                encoding="utf-8-sig")))
stops = [s for s in csv.DictReader(open(os.path.join(OUT, "region14_transit_stops.csv"),
                                       encoding="utf-8-sig")) if s["name"]]
pop_grid = {r["mahalle"]: int(r["population_table"])
            for r in csv.DictReader(open(os.path.join(OUT, "region14_population_grid.csv"),
                                         encoding="utf-8-sig"))}
cells = json.load(open(os.path.join(OUT, "region14_population_cells.geojson")))["features"]
print("pois", len(pois), "stops", len(stops), "cells", len(cells), flush=True)

# park shapes: green polygons plus park points
GREEN_LU = {"park", "grass", "forest", "recreation_ground", "garden", "meadow",
            "village_green", "playground", "shrubbery"}
GREEN_NAT = {"wood", "scrub", "grassland", "heath"}
GREEN_LEISURE = {"park", "garden", "playground"}
luse = json.load(open(os.path.join(OUT, "region14_landuse.geojson")))
green_polys = []
green_pts = []
for f in luse["features"]:
    p = f["properties"]
    if (p.get("type") in GREEN_LU or p.get("natural") in GREEN_NAT
            or p.get("leisure") in GREEN_LEISURE):
        g = shape(f["geometry"]).intersection(bd)
        if not g.is_empty:
            green_polys.append(g)
for p in pois:
    if p["category_raw"] in ("park", "garden"):
        green_pts.append((float(p["lon"]), float(p["lat"])))
green_union = unary_union(green_polys) if green_polys else None
green_m = transform(proj, green_union) if green_union is not None else None
green_area_km2 = green_m.area / 1e6 if green_m is not None else 0.0

points = defaultdict(list)
for r in pois:
    for key, (_l, cats, _rad) in SERVICES.items():
        if cats and r["category_raw"] in cats:
            points[key].append((float(r["lon"]), float(r["lat"])))
for s in stops:
    points["transit"].append((float(s["lon"]), float(s["lat"])))

# access shapes in metres
shapes_m = {}
for key, (_l, _c, radius) in SERVICES.items():
    if key == "park":
        parts = ([green_m] if green_m is not None else []) + \
                [Point(proj(lon, lat)) for lon, lat in green_pts]
        shapes_m[key] = unary_union([p.buffer(radius) for p in parts]) if parts else None
    else:
        shapes_m[key] = (unary_union([Point(proj(lon, lat)).buffer(radius)
                                      for lon, lat in points[key]])
                         if points[key] else None)

official = []
for f in json.load(open(os.path.join(D14, "official_mahalle14.geojson")))["features"]:
    p = f["properties"]
    g = shape(f["geometry"]).intersection(bd)
    if not g.is_empty:
        official.append({"name": p["name"], "population": pop_grid.get(p["name"], 0),
                         "geom": g,
                         "area_km2": g.area * M_LAT * M_LON / 1e6})
pop_total = sum(o["population"] for o in official)

# cells per mahalle
cell_in = defaultdict(list)
for f in cells:
    g = shape(f["geometry"])
    pt = g.representative_point()
    for o in official:
        if o["geom"].contains(pt):
            cell_in[o["name"]].append(f["properties"]["pop"])
            break

rows = []
district_counts = {k: len(v) for k, v in points.items()}
for o in sorted(official, key=lambda x: -x["population"]):
    g = o["geom"]
    gm = transform(proj, g)
    rp = (g.representative_point().x, g.representative_point().y)
    row = {"mahalle": o["name"], "area_km2": round(o["area_km2"], 3),
           "population": o["population"],
           "pop_density_km2": round(o["population"] / o["area_km2"])
           if o["area_km2"] else 0}
    for key, (label, _c, radius) in SERVICES.items():
        if key == "park":
            inside = 0
            nearest = None
            if green_union is not None:
                d = green_m.distance(Point(proj(*rp))) if green_m is not None else None
                if d is not None:
                    nearest = d
            for lon, lat in green_pts:
                dd = dist_m(rp, (lon, lat))
                nearest = dd if nearest is None else min(nearest, dd)
        else:
            both = [pt for pt in points[key]]
            inside = sum(1 for lon, lat in both if g.contains(Point(lon, lat)))
            nearest = min((dist_m(rp, pt) for pt in both), default=None)
        beyond = 0
        if shapes_m[key] is not None and gm.area:
            inside_m = gm.intersection(shapes_m[key]).area
            # residents outside the access shape
            for f in cells:
                pt = shape(f["geometry"]).representative_point()
                if g.contains(pt) and not shapes_m[key].contains(Point(proj(pt.x, pt.y))):
                    beyond += f["properties"]["pop"]
        row[f"{key}_count"] = inside
        row[f"{key}_per_10000"] = (round(inside / o["population"] * 10000, 1)
                                    if o["population"] else "")
        row[f"{key}_nearest_m"] = round(nearest) if nearest is not None else ""
        row[f"{key}_people_beyond"] = round(beyond)
        row[f"{key}_beyond_pct"] = (round(beyond / o["population"] * 100)
                                     if o["population"] else "")
    a = green_m.intersection(gm).area / 1e6 if green_m is not None else 0.0
    row["green_km2"] = round(a, 3)
    row["green_m2_per_person"] = round(a * 1e6 / o["population"], 1) if o["population"] else ""
    row["green_gap_m2"] = (round(max(0.0, GREEN_STANDARD * o["population"] - a * 1e6))
                           if o["population"] else "")
    rows.append(row)

with open(os.path.join(OUT, "region14_services.csv"), "w", newline="",
          encoding="utf-8-sig") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
    w.writeheader()
    w.writerows(rows)

# district comparison: rate per 10,000 and share of people beyond the radius
summary = {"population": pop_total, "official_mahalle": len(rows),
           "green_km2": round(green_area_km2, 3),
           "green_m2_per_person": round(green_area_km2 * 1e6 / pop_total, 1),
           "green_standard": GREEN_STANDARD, "services": {}}
for key, (label, _c, radius) in SERVICES.items():
    total = district_counts[key] if key != "park" else len(green_polys) + len(green_pts)
    beyond = sum(r[f"{key}_people_beyond"] for r in rows)
    weakest = sorted(rows, key=lambda r: -(r[f"{key}_beyond_pct"] or 0))[:5]
    summary["services"][key] = {
        "label": label, "count": total, "radius_m": radius,
        "per_10000": round(total / pop_total * 10000, 2),
        "people_beyond": beyond,
        "beyond_pct": round(beyond / pop_total * 100),
        "weakest": [{"mahalle": r["mahalle"], "beyond_pct": r[f"{key}_beyond_pct"],
                     "per_10000": r[f"{key}_per_10000"]} for r in weakest],
    }
    vals = [r[f"{key}_per_10000"] for r in rows if r[f"{key}_per_10000"] != ""]
    med = sorted(vals)[len(vals) // 2] if vals else 0
    summary["services"][key]["median_per_10000"] = med
    summary["services"][key]["below_half_median"] = [
        r["mahalle"] for r in rows
        if r[f"{key}_per_10000"] != "" and r[f"{key}_per_10000"] < med / 2]

summary["green_gap_m2"] = round(sum(r["green_gap_m2"] for r in rows
                                   if r["green_gap_m2"] != ""))
summary["green_mahalle_below_10"] = [r["mahalle"] for r in rows
                                     if r["green_m2_per_person"] != ""
                                     and r["green_m2_per_person"] < GREEN_STANDARD]
summary["note_radius"] = ("شعاع دسترسی یک فرض رایج برنامه‌ریزی است، نه استاندارد رسمی تهران. "
                          "برای سبز (۱۰ مترمربع) و حمل‌ونقل (۳۵۰ متر) منبع رسمی هست.")
summary["note_count"] = ("شمارش خدمات از OpenStreetMap است؛ ثبت ناقص است، پس عدد واقعی "
                         "بیشتر و شکاف کمتر از این است.")
json.dump(summary, open(os.path.join(OUT, "services14.json"), "w"),
          ensure_ascii=False, indent=1)
print(json.dumps({k: v for k, v in summary.items() if k != "services"},
                 ensure_ascii=False, indent=1))
for key, s in summary["services"].items():
    print(key, s["count"], s["per_10000"], s["beyond_pct"], "beyond", s["people_beyond"])
