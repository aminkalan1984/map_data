"""Satellite land-surface temperature (LST) per official mahalle: District 14.

Uses the ESA CCI land-surface-temperature product (MODIS Terra, L3C, 0.01 degree,
monthly composite) served by CEDA through OPeNDAP. Only a small subset around
District 14 is downloaded. Values are in kelvin after scale/offset; they are
reported in Celsius. August 2018 is used as the summer month.

Output:
  out14/region14_heat_island.csv   one row per official mahalle
  out14/heat_island14.json         district totals and notes
"""
import csv
import json
import math
import os
import re
import time

import requests
from shapely.geometry import Point, shape
from shapely.strtree import STRtree

BASE = os.path.dirname(os.path.abspath(__file__))
D14 = os.path.join(BASE, "data14")
OUT = os.path.join(BASE, "out14")
M_LAT = 111320.0
M_LON = 111320.0 * math.cos(math.radians(35.665))

URL = ("https://dap.ceda.ac.uk/thredds/dodsC/neodc/esacci/land_surface_temperature/"
       "data/TERRA_MODIS/L3C/0.01/v3.00/monthly/2018/08/"
       "ESACCI-LST-L3C-LST-MODIST-0.01deg_1MONTHLY_DAY-20180801000000-fv3.00.nc")


def fetch_subset(lat0, lat1, lon0, lon1):
    q = "lst[0][%d:%d][%d:%d]" % (lat0, lat1, lon0, lon1)
    r = requests.get(URL + ".ascii?" + q, timeout=120)
    r.raise_for_status()
    return r.text


def parse_ascii(text):
    # lat and lon arrays
    lat = []
    lon = []
    mlat = re.search(r"lst\.lat\[\d+\]\n((?:[\d.,E+\-\s]+\n?)+)", text)
    if mlat:
        lat = [float(x) for x in re.findall(r"[\d.E+\-]+", mlat.group(1))]
    mlon = re.search(r"lst\.lon\[\d+\]\n((?:[\d.,E+\-\s]+\n?)+)", text)
    if mlon:
        lon = [float(x) for x in re.findall(r"[\d.E+\-]+", mlon.group(1))]
    # values: lines like [0][3], 4401, 4369, ...
    grid = {}
    for line in text.splitlines():
        mm = re.match(r"\[0\]\[(\d+)\],\s*(.*)", line.strip())
        if mm:
            i = int(mm.group(1))
            vals = [int(x.strip()) for x in mm.group(2).split(",") if x.strip()]
            grid[i] = vals
    return lat, lon, grid


def main():
    bd = shape(json.load(open(os.path.join(D14, "boundary_14.geojson")))["geometry"])
    official = []
    for f in json.load(open(os.path.join(D14, "official_mahalle14.geojson")))["features"]:
        p = f["properties"]
        g = shape(f["geometry"]).intersection(bd)
        if not g.is_empty:
            official.append({"name": p["name"], "population": p["population"] or 0,
                             "geom": g})
    off_tree = STRtree([o["geom"] for o in official])

    def owner(lon, lat):
        res = off_tree.query(Point(lon, lat), predicate="intersects")
        if len(res):
            return official[int(res[0])]["name"]
        best = None
        for o in official:
            d = (o["geom"].centroid.x - lon) ** 2 + (o["geom"].centroid.y - lat) ** 2
            if best is None or d < best[0]:
                best = (d, o["name"])
        return best[1] if best else None

    # indices with one-cell margin
    minx, miny, maxx, maxy = bd.bounds
    lat0 = int((miny + 90) / 0.01) - 1
    lat1 = int((maxy + 90) / 0.01) + 1
    lon0 = int((minx + 180) / 0.01) - 1
    lon1 = int((maxx + 180) / 0.01) + 1

    text = fetch_subset(lat0, lat1, lon0, lon1)
    lat, lon, grid = parse_ascii(text)
    print("fetched", len(lat), "x", len(lon), "cells", flush=True)

    # collect per mahalle
    from collections import defaultdict
    vals = defaultdict(list)
    all_vals = []
    cells_list = []
    for i, la in enumerate(lat):
        for j, lo in enumerate(lon):
            if i not in grid or j >= len(grid[i]):
                continue
            raw = grid[i][j]
            if raw == -32768:
                continue
            lst_c = raw * 0.01  # Celsius
            if not bd.contains(Point(lo, la)):
                continue
            name = owner(lo, la)
            if name is None:
                continue
            vals[name].append(lst_c)
            all_vals.append(lst_c)
            cells_list.append((lo, la, lst_c))

    district_min = min(all_vals)
    district_mean = sum(all_vals) / len(all_vals)
    district_max = max(all_vals)

    rows = []
    for o in sorted(official, key=lambda x: -x["population"]):
        name = o["name"]
        v = vals.get(name, [])
        if not v and cells_list:
            # nearest cell to mahalle centroid
            cx, cy = o["geom"].centroid.x, o["geom"].centroid.y
            nearest = min(cells_list, key=lambda c: (c[0]-cx)**2 + (c[1]-cy)**2)
            v = [nearest[2]]
        mean = (sum(v) / len(v)) if v else None
        rows.append({
            "mahalle": name,
            "area_km2": round(o["geom"].area * M_LAT * M_LON / 1e6, 3),
            "population": o["population"],
            "lst_cells": len(v),
            "lst_mean_c": round(mean, 2) if mean is not None else "",
            "lst_min_c": round(min(v), 2) if v else "",
            "lst_max_c": round(max(v), 2) if v else "",
            "uhi_intensity_c": round(mean - district_min, 2) if mean is not None else "",
            "above_district_mean_c": round(mean - district_mean, 2) if mean is not None else "",
        })

    rows.sort(key=lambda r: -r["population"])
    with open(os.path.join(OUT, "region14_heat_island.csv"), "w", newline="",
              encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    summary = {
        "source": "ESA CCI land surface temperature, MODIS Terra, L3C, 0.01 deg",
        "month": "2018-08",
        "product_version": "v3.00",
        "mahalle_count": len(rows),
        "population": sum(r["population"] for r in rows),
        "district_lst_mean_c": round(district_mean, 2),
        "district_lst_min_c": round(district_min, 2),
        "district_lst_max_c": round(district_max, 2),
        "cells_in_district": len(all_vals),
        "cell_size_deg": 0.01,
        "worst_uhi": sorted(rows, key=lambda r: -(r["uhi_intensity_c"] if r["uhi_intensity_c"] != "" else 0))[:5],
        "coolest": sorted(rows, key=lambda r: (r["lst_mean_c"] if r["lst_mean_c"] != "" else 999))[:5],
        "note": ("LST is the monthly composite for August 2018 from MODIS Terra via "
                 "CEDA OPeNDAP. Values are degrees Celsius (raw*0.01). Resolution is "
                 "about 1 km, so mahalle differences are coarse. Cloud gaps are filled "
                 "by the product."),
    }
    json.dump(summary, open(os.path.join(OUT, "heat_island14.json"), "w"),
              ensure_ascii=False, indent=1)
    print(json.dumps({k: v for k, v in summary.items()
                      if k not in ("worst_uhi", "coolest")}, ensure_ascii=False, indent=1))
    for r in rows[:6]:
        print(r["mahalle"], r["lst_mean_c"], r["uhi_intensity_c"], r["lst_cells"])


if __name__ == "__main__":
    main()
