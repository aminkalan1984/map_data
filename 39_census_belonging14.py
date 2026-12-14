"""Census 1395 block aggregates for sense of belonging, for the 21 official
mahalles of District 14, Tehran.

What it does
  1. Reads a census block file (shapefile, CSV or XLSX) that carries the 1395
     block attributes: housing tenure, total households, migrants.
  2. Joins every block to a mahalle, by polygon or by point in the mahalle
     polygon.
  3. Aggregates to the 21 mahalles:
       pct_owner_occupied   share of dwelling units that are owner occupied
       pct_renter           share that are mortgaged or rented
       non_migrant_share    proxy for length of residence: 1 - migrants/population
  4. Rebuilds the sense-of-belonging score with the new indicators and writes
     the covered share of the weight.

The block tables do NOT contain duration of residence.  They contain the total
number of migrants per block.  non_migrant_share is therefore a proxy, not the
"5 years or more" indicator.

Usage
  python3 39_census_belonging14.py data14/census_blocks_1395_d14.shp
  python3 39_census_belonging14.py data14/blocks_1395.gdb   (pick the tenure layer)
  python3 39_census_belonging14.py path/to/blocks.csv
  python3 39_census_belonging14.py path/to/blocks.xlsx

Outputs
  out14/region14_census_belonging.csv   21 rows, one per official mahalle
  out14/belonging_census14.json         coverage, unassigned blocks, notes
"""
import csv
import json
import math
import os
import sys

from shapely.geometry import Point, shape
from shapely.ops import nearest_points
from shapely.prepared import prep
from shapely.strtree import STRtree

BASE = os.path.dirname(os.path.abspath(__file__))
D14 = os.path.join(BASE, "data14")
OUT = os.path.join(BASE, "out14")
MAHALLE = os.path.join(D14, "official_mahalle14.geojson")

OWNER = ["ملکی عرصه واعیان/اعیان", "ملکی عرصه و اعیان / اعیان", "ملکی",
         "مالک", "owner occupied", "owner"]
RENTER = ["رهن/استیجاری", "رهنی و استیجاری", "رهن و استیجاری", "استیجاری",
          "اجاره", "renter", "rented"]
OTHER = ["سایر", "other"]
NOT_STATED = ["اظهارنشده", "اظهار نشده", "نامشخص", "not stated", "notstated", "not_stated"]
HOUSEHOLDS = ["تعداد کل خانوار", "خانوار", "households", "household"]
POPULATION = ["جمعیت کل", "جمعیت", "population", "pop"]
MIGRANTS = ["کل مهاجران", "مهاجران", "migrants", "migrant"]
LON = ["lon", "longitude", "x", "طول جغرافیایی", "طول"]
LAT = ["lat", "latitude", "y", "عرض جغرافیایی", "عرض"]


def norm(text):
    s = str(text).strip().replace("\u200c", " ")
    s = s.replace("ي", "ی").replace("ك", "ک").replace("ۀ", "ه")
    s = s.replace("_", " ").lower()
    return " ".join(s.split())


def find_col(columns, aliases, exclude=()):
    """Exact match first, then substring.  Skip columns that hold another concept."""
    normed = {c: norm(c) for c in columns}
    for alias in aliases:
        a = norm(alias)
        for c, n in normed.items():
            if n == a and not any(x in n for x in exclude):
                return c
    for alias in aliases:
        a = norm(alias)
        for c, n in normed.items():
            if a in n and not any(x in n for x in exclude):
                return c
    return None


def _select_gdb_layer(path):
    """Pick the GeoDatabase layer that carries the tenure columns."""
    import fiona
    layers = fiona.listlayers(path)
    own = {norm(a) for a in OWNER}
    ren = {norm(a) for a in RENTER}
    best = (0, layers[0])
    for layer in layers:
        try:
            with fiona.open(path, layer=layer, encoding="UTF-8") as src:
                cols = {norm(c) for c in src.schema["properties"]}
        except Exception:
            continue
        score = len(cols & own) + len(cols & ren)
        if score > best[0]:
            best = (score, layer)
    return best[1]


def read_rows(path):
    """Return (columns, rows).  rows are dicts plus '_geom' (Point or None)."""
    ext = os.path.splitext(path)[1].lower()
    if ext in (".shp", ".gdb"):
        import fiona
        from pyproj import Transformer
        layer = _select_gdb_layer(path) if ext == ".gdb" else None
        if layer is not None:
            print("geodatabase layer:", layer, flush=True)
        rows, columns = [], None
        src = None
        for kwargs in (({"encoding": "UTF-8", "layer": layer},
                        {"layer": layer},
                        {"encoding": "UTF-8"}, {})):  # Persian DBF needs UTF-8
            try:
                src = fiona.open(path, **kwargs)
                break
            except Exception:
                src = None
        if src is None:
            raise SystemExit("Cannot open shapefile: " + path)
        with src:
            columns = list(src.schema["properties"])
            tr = None
            if src.crs:
                tr = Transformer.from_crs(src.crs, "EPSG:4326", always_xy=True)
            for feat in src:
                rec = dict(feat["properties"])
                geom = shape(feat["geometry"]) if feat["geometry"] else None
                if geom is not None and tr is not None:
                    from shapely.ops import transform as shp_transform
                    geom = shp_transform(tr.transform, geom)
                rec["_geom"] = geom
                rows.append(rec)
        return columns, rows

    if ext in (".xlsx", ".xlsm"):
        from openpyxl import load_workbook
        wb = load_workbook(path, read_only=True, data_only=True)
        ws = wb[wb.sheetnames[0]]
        it = ws.iter_rows(values_only=True)
        header = [str(h) if h is not None else "" for h in next(it)]
        rows = [dict(zip(header, r)) for r in it if any(v is not None for v in r)]
        wb.close()
        for r in rows:
            r["_geom"] = None
        return header, rows

    with open(path, encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        rows = []
        for r in reader:
            r["_geom"] = None
            rows.append(r)
        return list(reader.fieldnames or []), rows


def number(value):
    if value is None or value == "":
        return 0.0
    if isinstance(value, (int, float)):
        return float(value)
    s = str(value).strip().replace(",", "").replace("،", "")
    s = s.replace("٫", ".").encode("ascii", "ignore").decode() or "0"
    try:
        return float(s)
    except ValueError:
        return 0.0


def minmax(values, direction="+"):
    vals = [v for v in values if v is not None]
    if not vals:
        return [0.0] * len(values)
    lo, hi = min(vals), max(vals)
    out = []
    for v in values:
        if v is None:
            out.append(0.0)
        elif hi == lo:
            out.append(50.0)
        else:
            x = (v - lo) / (hi - lo) * 100
            out.append(round(100 - x if direction == "-" else x, 1))
    return out


def main():
    if len(sys.argv) < 2:
        print("Give the census block file: python3 39_census_belonging14.py <file>")
        print("The file must hold the 1395 block tenure columns.  See")
        print("out14/census_request.md for how to obtain it.")
        return 2
    path = sys.argv[1]
    if not os.path.exists(path):
        print("File not found:", path)
        return 2

    features = json.load(open(MAHALLE, encoding="utf-8"))["features"]
    names = [f["properties"]["name"] for f in features]
    codes = [f["properties"].get("code") for f in features]
    geoms = [shape(f["geometry"]) for f in features]
    prepared = [prep(g) for g in geoms]

    columns, rows = read_rows(path)
    col_owner = find_col(columns, OWNER, exclude=("نوع", "سکونت"))
    col_renter = find_col(columns, RENTER, exclude=("نوع", "سکونت"))
    col_other = find_col(columns, OTHER, exclude=("نوع", "سکونت", "محل"))
    col_ns = find_col(columns, NOT_STATED, exclude=("نوع", "سکونت"))
    col_hh = find_col(columns, HOUSEHOLDS)
    col_pop = find_col(columns, POPULATION)
    col_mig = find_col(columns, MIGRANTS)
    if not col_owner or not col_renter:
        print("ERROR: tenure columns not found.  Columns in the file:")
        for c in columns:
            print("  -", c)
        print("Need:", OWNER[0], "and", RENTER[0])
        return 2
    print("columns: owner=%r renter=%r other=%r not_stated=%r households=%r migrants=%r"
          % (col_owner, col_renter, col_other, col_ns, col_hh, col_mig), flush=True)

    # geometry: shapefile geometry, else lon/lat columns
    if rows and rows[0]["_geom"] is None:
        col_lon = find_col(columns, LON)
        col_lat = find_col(columns, LAT)
        if not col_lon or not col_lat:
            print("ERROR: no geometry and no lon/lat columns.  A table of block "
                  "codes alone cannot be joined; ask for the shapefile or the "
                  "block centroid coordinates.")
            return 2
        for r in rows:
            try:
                r["_geom"] = Point(number(r[col_lon]), number(r[col_lat]))
            except Exception:
                r["_geom"] = None

    agg = {n: {"owner": 0.0, "renter": 0.0, "other": 0.0, "ns": 0.0,
               "households": 0.0, "population": 0.0, "migrants": 0.0,
               "blocks": 0} for n in names}
    unassigned = 0
    for r in rows:
        geom = r["_geom"]
        if geom is None or geom.is_empty:
            unassigned += 1
            continue
        pt = geom if geom.geom_type == "Point" else geom.representative_point()
        target = None
        for name, pg in zip(names, prepared):
            if pg.contains(pt):
                target = name
                break
        if target is None:  # blocks that sit on a boundary
            tree = STRtree(geoms)
            idx = tree.nearest(pt)
            if geoms[int(idx)].distance(pt) * 111320.0 <= 150:
                target = names[int(idx)]
        if target is None:
            unassigned += 1
            continue
        a = agg[target]
        a["owner"] += number(r[col_owner])
        a["renter"] += number(r[col_renter])
        a["other"] += number(r[col_other]) if col_other else 0.0
        a["ns"] += number(r[col_ns]) if col_ns else 0.0
        a["households"] += number(r[col_hh]) if col_hh else 0.0
        a["population"] += number(r[col_pop]) if col_pop else 0.0
        a["migrants"] += number(r[col_mig]) if col_mig else 0.0
        a["blocks"] += 1

    result = []
    for code, name in zip(codes, names):
        a = agg[name]
        known = a["owner"] + a["renter"] + a["other"]
        tenure_total = known + a["ns"]
        pct_owner = round(a["owner"] / known * 100, 1) if known else None
        pct_renter = round(a["renter"] / known * 100, 1) if known else None
        pct_ns = round(a["ns"] / tenure_total * 100, 1) if tenure_total else None
        non_migrant = None
        if a["population"]:
            non_migrant = round(max(0.0, 1 - a["migrants"] / a["population"]) * 100, 1)
        result.append({
            "mahalle": name,
            "mahalle_code": code,
            "blocks": int(a["blocks"]),
            "households": int(a["households"]),
            "population": int(a["population"]),
            "dwelling_units": int(tenure_total),
            "owner_occupied_units": int(a["owner"]),
            "renter_units": int(a["renter"]),
            "pct_owner_occupied": pct_owner,
            "pct_renter": pct_renter,
            "pct_tenure_not_stated": pct_ns,
            "migrants": int(a["migrants"]),
            "non_migrant_share": non_migrant,
        })

    # rebuild the belonging score from the available indicators
    base = {}
    base_path = os.path.join(OUT, "region14_culture_trust.csv")
    if os.path.exists(base_path):
        for r in csv.DictReader(open(base_path, encoding="utf-8-sig")):
            base[r["mahalle"]] = r
    parts = [
        ("pct_people_within_400m_daily", 0.20, "+"),
        ("gathering_per_10000", 0.15, "+"),
        ("pct_owner_occupied", 0.15, "+"),
        ("non_migrant_share", 0.25, "+"),
    ]
    used = 0.0
    for name in names:
        row = next(x for x in result if x["mahalle"] == name)
        for col, w, _d in parts:
            if row.get(col) is None and base.get(name, {}).get(col) not in (None, ""):
                row[col] = float(base[name][col])
        row["_parts"] = [row.get(c) for c, _w, _d in parts if row.get(c) is not None]
        row["_weights"] = [w for c, w, _d in parts if row.get(c) is not None]
        used = round(sum(row["_weights"]), 2)

    for i, (col, w, direction) in enumerate(parts):
        vals = [r.get(col) for r in result]
        if any(v is not None for v in vals):
            scaled = minmax(vals, direction)
            for r, s in zip(result, scaled):
                r["_scaled_" + str(i)] = s
    for r in result:
        num = sum(s * w for (c, w, _d), s in
                  zip(parts, [r.get("_scaled_" + str(i)) for i in range(len(parts))])
                  if r.get(c) is not None and s is not None)
        den = sum(w for c, w, _d in parts if r.get(c) is not None)
        r["belonging_score_census"] = round(num / den, 1) if den else None

    fields = ["mahalle", "mahalle_code", "blocks", "households", "population",
              "dwelling_units", "owner_occupied_units", "renter_units",
              "pct_owner_occupied", "pct_renter", "pct_tenure_not_stated", "migrants",
              "non_migrant_share", "pct_people_within_400m_daily",
              "gathering_per_10000", "belonging_score_census"]
    os.makedirs(OUT, exist_ok=True)
    out_csv = os.path.join(OUT, "region14_census_belonging.csv")
    with open(out_csv, "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(result)

    assigned = sum(r["blocks"] for r in result)
    summary = {
        "source_file": os.path.relpath(path, BASE),
        "blocks_read": len(rows),
        "blocks_assigned": assigned,
        "blocks_unassigned": unassigned,
        "mahalle_count": len(result),
        "population_total": sum(r["population"] for r in result),
        "households_total": sum(r["households"] for r in result),
        "dwelling_units_total": sum(r["dwelling_units"] for r in result),
        "belonging_weight_covered_pct": round(used * 100),
        "indicators_used": [c for c, w, d in parts],
        "missing": ["felt belonging (survey, weight 0.25)"],
        "duration_of_residence": ("not in the block tables; non_migrant_share is a "
                                 "proxy.  The '5 years or more' indicator needs "
                                 "the detailed census table or a survey."),
    }
    json.dump(summary, open(os.path.join(OUT, "belonging_census14.json"), "w",
                            encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    print("wrote", os.path.relpath(out_csv, BASE))
    return 0


if __name__ == "__main__":
    sys.exit(main())
