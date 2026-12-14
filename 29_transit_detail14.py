"""Transit detail per official mahalle: District 14.

Separates metro from bus, counts parking, and — using the 100 m population
grid — reports how many residents live within 500 m and 800 m of a metro
station. That is the number that matters for the district's main access
indicator, not the station count alone.

Output:
  out14/region14_transit_detail.csv   one row per official mahalle
  out14/transit_detail14.json        district totals and notes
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

stops = list(csv.DictReader(open(os.path.join(OUT, "region14_transit_stops.csv"),
                                encoding="utf-8-sig")))
pois = list(csv.DictReader(open(os.path.join(OUT, "region14_pois.csv"),
                                encoding="utf-8-sig")))
cells = json.load(open(os.path.join(OUT, "region14_population_cells.geojson")))["features"]

def proj(lon, lat):
    return ((lon - 51.48) * M_LON, (lat - 35.66) * M_LAT)

def dist_m(a, b):
    R = 6371008.8
    p1, p2 = math.radians(a[1]), math.radians(b[1])
    dp = p2 - p1
    dl = math.radians(b[0] - a[0])
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * R * math.asin(math.sqrt(h))

metro_stops = [(s, float(s["lon"]), float(s["lat"]))
               for s in stops if s["kind"] == "مترو"]
bus_stops = [(s, float(s["lon"]), float(s["lat"]))
             for s in stops if s["kind"] == "اتوبوس"]

parking = []
for p in pois:
    if p["category_raw"] in ("parking", "parking_space", "parking_entrance"):
        try:
            parking.append((float(p["lon"]), float(p["lat"]), p.get("capacity", "")))
        except (ValueError, TypeError):
            pass

# population within radius of any metro station
def people_within(mahalle_geom, radius):
    total = 0
    for f in cells:
        pt = __import__("shapely.geometry", fromlist=["shape"]).shape(f["geometry"]).representative_point()
        if not mahalle_geom.contains(pt):
            continue
        lon, lat = pt.x, pt.y
        if any(dist_m((lon, lat), (ms[1], ms[2])) <= radius for ms in metro_stops):
            total += f["properties"]["pop"]
    return int(round(total))

rows = []
for o in sorted(official, key=lambda x: -x["population"]):
    name = o["name"]
    g = o["geom"]
    metro_here = [ms for ms in metro_stops if g.contains(
        __import__("shapely.geometry", fromlist=["Point"]).Point(ms[1], ms[2]))]
    bus_here = [bs for bs in bus_stops if g.contains(
        __import__("shapely.geometry", fromlist=["Point"]).Point(bs[1], bs[2]))]
    park_here = [pk for pk in parking if g.contains(
        __import__("shapely.geometry", fromlist=["Point"]).Point(pk[0], pk[1]))]
    cap = 0
    for pk in park_here:
        try:
            cap += int(float(pk[2]))
        except (ValueError, TypeError):
            pass
    pop = o["population"]
    w500 = people_within(g, 500)
    w800 = people_within(g, 800)
    rows.append({
        "mahalle": name,
        "area_km2": round(o["area_km2"], 3),
        "population": pop,
        "metro_stations": len(metro_here),
        "metro_station_names": "; ".join(s["name"] for s, _, _ in metro_here),
        "residents_within_500m_metro": w500,
        "residents_within_500m_metro_pct": round(w500 / pop * 100, 1) if pop else "",
        "residents_within_800m_metro": w800,
        "residents_within_800m_metro_pct": round(w800 / pop * 100, 1) if pop else "",
        "bus_stops": len(bus_here),
        "bus_stops_per_km2": round(len(bus_here) / o["area_km2"], 1) if o["area_km2"] else 0,
        "bus_stops_per_10000": round(len(bus_here) / pop * 10000, 1) if pop else "",
        "transit_stops_total": len(metro_here) + len(bus_here),
        "transit_stops_per_km2": round((len(metro_here) + len(bus_here)) / o["area_km2"], 1)
        if o["area_km2"] else 0,
        "parking_facilities": len(park_here),
        "parking_capacity": cap if cap else "",
        "parking_per_10000": round(len(park_here) / pop * 10000, 1) if pop else "",
    })

with open(os.path.join(OUT, "region14_transit_detail.csv"), "w", newline="",
          encoding="utf-8-sig") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
    w.writeheader()
    w.writerows(rows)

tot_pop = sum(r["population"] for r in rows)
w500 = sum(r["residents_within_500m_metro"] for r in rows)
w800 = sum(r["residents_within_800m_metro"] for r in rows)
summary = {
    "official_mahalle": len(rows),
    "metro_stations": len(metro_stops),
    "bus_stops": len(bus_stops),
    "bus_routes": 46,
    "metro_routes": 6,
    "parking_facilities": len(parking),
    "residents_within_500m_metro": w500,
    "residents_within_500m_metro_pct": round(w500 / tot_pop * 100, 1),
    "residents_within_800m_metro": w800,
    "residents_within_800m_metro_pct": round(w800 / tot_pop * 100, 1),
    "mahalle_with_no_metro": [r["mahalle"] for r in rows if r["metro_stations"] == 0],
    "note": ("Metro coverage uses the 100 m population grid, so the number is "
             "residents, not metres. Bus route geometry is not clipped to "
             "mahalle here; only stops are counted per mahalle."),
}
json.dump(summary, open(os.path.join(OUT, "transit_detail14.json"), "w"),
          ensure_ascii=False, indent=1)
print(json.dumps(summary, ensure_ascii=False, indent=1))
for r in rows[:6]:
    print(r["mahalle"], r["metro_stations"], r["residents_within_800m_metro_pct"],
          r["bus_stops"], r["parking_facilities"])
