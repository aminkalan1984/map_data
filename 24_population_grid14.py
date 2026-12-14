"""Block-level population for District 14 from a 100 m population grid.

The 21 official mahalle populations from the Tehran municipality table stay
fixed (489,101 people). Instead of spreading each mahalle by area, this script
reads the GHSL GHS-POP 2020 100 m grid (JRC), assigns every cell to an official
mahalle, and scales the cells inside that mahalle so their sum equals the
official number. The result is a block-level picture that keeps the official
totals per mahalle.

Output:
  out14/region14_population_grid.csv        per official mahalle: table, grid, factor
  out14/region14_population.csv             per OSM mahalle, from the cells
  out14/region14_population_cells.geojson   the 100 m cells with people
  out14/region14_buildings_pop.csv          buildings + population estimate
  out14/population14_grid.json              totals, factors, comparison
"""
import csv
import json
import math
import os
import urllib.request
import zipfile
from collections import defaultdict

import numpy as np
from shapely import STRtree
from shapely.geometry import Point, box, shape

BASE = os.path.dirname(os.path.abspath(__file__))
D14 = os.path.join(BASE, "data14")
OUT = os.path.join(BASE, "out14")
POPDIR = os.path.join(D14, "population")
RASTER = os.path.join(POPDIR, "GHS_POP_E2020_GLOBE_R2023A_4326_3ss_V1_0_R6_C24.tif")
URL = ("https://jeodpp.jrc.ec.europa.eu/ftp/jrc-opendata/GHSL/GHS_POP_GLOBE_R2023A/"
       "GHS_POP_E2020_GLOBE_R2023A_4326_3ss/V1-0/tiles/"
       "GHS_POP_E2020_GLOBE_R2023A_4326_3ss_V1_0_R6_C24.zip")
M_LAT = 111320.0
M_LON = 111320.0 * math.cos(math.radians(35.665))
MIN_COVER = 0.20

bd = shape(json.load(open(os.path.join(D14, "boundary_14.geojson")))["geometry"])
minx, miny, maxx, maxy = bd.bounds

if not os.path.exists(RASTER):
    os.makedirs(POPDIR, exist_ok=True)
    print("downloading GHSL 100 m tile R6_C24 (about 10 MB)", flush=True)
    zp = os.path.join(POPDIR, os.path.basename(URL))
    urllib.request.urlretrieve(URL, zp + ".part")
    os.replace(zp + ".part", zp)
    with zipfile.ZipFile(zp) as z:
        z.extractall(POPDIR)

import rasterio
from rasterio.windows import from_bounds

with rasterio.open(RASTER) as src:
    win = from_bounds(minx, miny, maxx, maxy, src.transform)
    data = src.read(1, window=win).astype("float64")
    tr = src.window_transform(win)
data[~np.isfinite(data)] = 0.0
data[data < 0] = 0.0
print("grid", data.shape, "raw sum in box", round(float(data.sum())), flush=True)

cells = []
for i in range(data.shape[0]):
    for j in range(data.shape[1]):
        v = float(data[i, j])
        if v <= 0:
            continue
        x0, y0 = tr * (j, i)
        x1, y1 = tr * (j + 1, i + 1)
        c = box(min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1))
        inter = c.intersection(bd).area / c.area if c.intersects(bd) else 0.0
        if inter <= 0:
            continue
        cells.append({"geom": c, "frac": inter, "raw": v * inter,
                      "lon": (c.bounds[0] + c.bounds[2]) / 2,
                      "lat": (c.bounds[1] + c.bounds[3]) / 2})
print("cells with people", len(cells), flush=True)

official = []
for f in json.load(open(os.path.join(D14, "official_mahalle14.geojson")))["features"]:
    p = f["properties"]
    g = shape(f["geometry"]).intersection(bd)
    if not g.is_empty:
        official.append({"name": p["name"], "population": p["population"] or 0,
                         "geom": g, "area_km2": g.area * M_LAT * M_LON / 1e6})
table_total = sum(o["population"] for o in official)

# every cell goes to the mahalle that holds its centre, else the largest overlap
off_tree = STRtree([o["geom"] for o in official])
by_off = defaultdict(float)
outside = 0.0
for c in cells:
    hit = off_tree.query(Point(c["lon"], c["lat"]), predicate="intersects")
    if len(hit):
        o = official[int(hit[0])]
    else:
        best, best_a = None, 0.0
        for o in official:
            a = o["geom"].intersection(c["geom"]).area
            if a > best_a:
                best, best_a = o, a
        if best is None:
            outside += c["raw"]
            c["owner"] = None
            continue
        o = best
    c["owner"] = o["name"]
    by_off[o["name"]] += c["raw"]

# scale inside each mahalle to its official number
factor = {}
for o in official:
    r = by_off.get(o["name"], 0.0)
    factor[o["name"]] = (o["population"] / r) if r > 0 else 0.0
for c in cells:
    if c["owner"] is None:
        c["pop"] = 0.0
    else:
        c["pop"] = c["raw"] * factor[c["owner"]]
print("outside official layer, raw people", round(outside), flush=True)

off_rows = []
for o in official:
    raw = by_off.get(o["name"], 0.0)
    f = factor[o["name"]]
    off_rows.append({
        "mahalle": o["name"], "area_km2": round(o["area_km2"], 3),
        "population_table": o["population"],
        "population_grid_raw": int(round(raw)),
        "scale": round(f, 3),
        "grid_share_pct": round(raw / (sum(by_off.values()) or 1) * 100, 1),
        "table_share_pct": round(o["population"] / table_total * 100, 1),
        "pop_density_km2": round(o["population"] / o["area_km2"]) if o["area_km2"] else "",
    })
off_rows.sort(key=lambda r: -r["population_table"])
with open(os.path.join(OUT, "region14_population_grid.csv"), "w", newline="",
          encoding="utf-8-sig") as f:
    w = csv.DictWriter(f, fieldnames=list(off_rows[0].keys()))
    w.writeheader()
    w.writerows(off_rows)

# ------------------------------------------------------------ per OSM mahalle
osm = []
for f in json.load(open(os.path.join(OUT, "region14_mahalleh.geojson")))["features"]:
    p = f["properties"]
    if p["level"] == "11":
        osm.append({"name": p["name"], "geom": shape(f["geometry"]),
                    "area_km2": p["area_km2"]})
cover = {m["name"]: sum(o["geom"].intersection(m["geom"]).area for o in official)
         / m["geom"].area for m in osm}
by_osm = defaultdict(float)
for c in cells:
    if c["pop"] <= 0:
        continue
    pt = Point(c["lon"], c["lat"])
    for m in osm:
        if m["geom"].contains(pt):
            by_osm[m["name"]] += c["pop"]
            break

old = {}
if os.path.exists(os.path.join(OUT, "region14_population_area_old.csv")):
    for r in csv.DictReader(open(os.path.join(OUT, "region14_population_area_old.csv"),
                                encoding="utf-8-sig")):
        old[r["mahalle"]] = r
elif os.path.exists(os.path.join(OUT, "region14_population.csv")):
    for r in csv.DictReader(open(os.path.join(OUT, "region14_population.csv"),
                                encoding="utf-8-sig")):
        old[r["mahalle"]] = r

rows = []
for m in osm:
    name = m["name"]
    pop = int(round(by_osm[name])) if cover[name] >= MIN_COVER else ""
    prev = old.get(name, {})
    rows.append({
        "mahalle": name, "area_km2": round(m["area_km2"], 3),
        "population": pop,
        "pop_density_km2": round(pop / m["area_km2"]) if pop else "",
        "official_coverage_pct": round(cover[name] * 100),
        "population_area_method": prev.get("population", ""),
        "method": "شبکه ۱۰۰ متری" if pop != "" else "خارج از محدوده رسمی",
        "official_sources": prev.get("official_sources", ""),
    })
if os.path.exists(os.path.join(OUT, "region14_population.csv")):
    os.replace(os.path.join(OUT, "region14_population.csv"),
               os.path.join(OUT, "region14_population_area_old.csv"))
with open(os.path.join(OUT, "region14_population.csv"), "w", newline="",
          encoding="utf-8-sig") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
    w.writeheader()
    w.writerows(rows)

# ------------------------------------------------------------ building layer
brows = list(csv.DictReader(open(os.path.join(OUT, "region14_buildings_merged.csv"),
                                encoding="utf-8-sig")))
for c in cells:
    c["foot"] = 0.0
    c["buildings"] = 0
tree = STRtree([c["geom"] for c in cells])
bidx = []
for r in brows:
    lon, lat = float(r["lon"]), float(r["lat"])
    hit = tree.query(Point(lon, lat), predicate="intersects")
    k = int(hit[0]) if len(hit) else None
    area = float(r["area_m2"] or 0)
    bidx.append((k, area))
    if k is not None:
        cells[k]["foot"] += area
        cells[k]["buildings"] += 1

unassigned = 0.0
for c in cells:
    if c["foot"] <= 0:
        unassigned += c["pop"]
        c["per_m2"] = 0.0
    else:
        c["per_m2"] = c["pop"] / c["foot"]

with open(os.path.join(OUT, "region14_buildings_pop.csv"), "w", newline="",
          encoding="utf-8-sig") as f:
    w = csv.DictWriter(f, fieldnames=list(brows[0].keys()) + ["pop_est", "pop_cell"])
    w.writeheader()
    for r, (k, area) in zip(brows, bidx):
        r = dict(r)
        r["pop_est"] = round(cells[k]["per_m2"] * area, 1) if k is not None else 0.0
        r["pop_cell"] = round(cells[k]["pop"], 1) if k is not None else 0.0
        w.writerow(r)

# ----------------------------------------------------------------- cell layer
feats = []
for c in cells:
    if c["pop"] < 1:
        continue
    ha = c["geom"].area * M_LAT * M_LON / 1e4
    feats.append({"type": "Feature",
                  "geometry": {"type": "Polygon",
                               "coordinates": [[[round(x, 6), round(y, 6)]
                                                for x, y in c["geom"].exterior.coords]]},
                  "properties": {"pop": round(c["pop"]),
                                 "pop_ha": round(c["pop"] / ha) if ha else 0,
                                 "buildings": c["buildings"],
                                 "mahalle": c["owner"] or ""}})
json.dump({"type": "FeatureCollection", "features": feats},
          open(os.path.join(OUT, "region14_population_cells.geojson"), "w"),
          ensure_ascii=False)

# ---------------------------------------------------------------- comparison
fac = sorted(((r["mahalle"], r["scale"], r["grid_share_pct"], r["table_share_pct"])
              for r in off_rows), key=lambda x: -abs(x[1] - 1))
old_pairs = []
for r in rows:
    if r["population"] and r["population_area_method"]:
        old_pairs.append((r["mahalle"], int(r["population_area_method"]),
                          r["population"], r["population"] - int(r["population_area_method"])))
old_pairs.sort(key=lambda p: -abs(p[3]))

summary = {
    "source": "GHSL GHS-POP 2020 100 m (JRC), tile R6_C24",
    "url": URL,
    "population_total": table_total,
    "cells_with_people": len(feats),
    "cell_size_m": 100,
    "official_mahalle": len(official),
    "grid_raw_total": round(sum(by_off.values())),
    "grid_vs_table_pct": round(sum(by_off.values()) / table_total * 100, 1),
    "outside_official_layer_people": round(outside),
    "factor_extremes": [{"mahalle": f[0], "scale": f[1],
                         "grid_share_pct": f[2], "table_share_pct": f[3]}
                        for f in fac[:6]],
    "factor_range": [round(min(f[1] for f in fac), 2),
                      round(max(f[1] for f in fac), 2)],
    "factor_note": ("ضریب بزرگ‌تر از ۱ یعنی GHSL در آن محله کمتر از جدول شهرداری "
                    "جمعیت گذاشته. این ضریب سطح را درست می‌کند، نه الگوی داخل محله را."),
    "osm_mahalle_max_change": old_pairs[0][3] if old_pairs else 0,
    "osm_changes": [{"mahalle": p[0], "area_method": p[1], "grid": p[2], "diff": p[3]}
                    for p in old_pairs[:8]],
    "people_in_cells_without_buildings": round(unassigned),
    "buildings": len(brows),
    "note": ("جمع هر محله رسمی ثابت ماند و شبکه فقط سهم بلوک‌ها را داد. "
             "GHSL توزیع را از تصویر ماهواره و سرشماری می‌سازد؛ در محله‌هایی که سهم شبکه "
             "با جدول زیاد تفاوت دارد (ستون ضریب)، عدد بلوک کم‌اعتبار است."),
}
json.dump(summary, open(os.path.join(OUT, "population14_grid.json"), "w"),
          ensure_ascii=False, indent=1)
print(json.dumps({k: v for k, v in summary.items()
                  if k not in ("factor_extremes", "osm_changes")},
                 ensure_ascii=False, indent=1))
print("factors:", [(f[0], f[1]) for f in fac[:6]])
print("osm change:", old_pairs[:4])
