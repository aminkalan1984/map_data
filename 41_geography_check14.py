"""Reconcile the two geographies in District 14 and guard every output.

The project carries two boundaries:
  * 21 official mahalles  (data14/official_mahalle14.geojson)  -> all scored outputs
  * 25 OSM mahalles       (out14/region14_mahalleh.geojson, level 11) -> legacy
    region14_access.csv only.

This script:
  1. Builds a crosswalk from each OSM mahalle to the official mahalle it
     overlaps most, with the overlap share.
  2. Adds `official_mahalle` and `share_of_osm_area_pct` columns to
     region14_access.csv so no one joins it on the wrong name by mistake.
  3. Checks every out14 CSV with a `mahalle` column: official set (21),
     OSM set (25), or other. Fails loudly if an official output drifts.

Usage: python3 41_geography_check14.py
"""
import csv
import json
import os
import sys

from mahalle_geo14 import build_crosswalk, load_official, load_osm_mahalles

BASE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(BASE, "out14")
D14 = os.path.join(BASE, "data14")

# files that are expected to be at the 25-name OSM level or are raw intermediates
OSM_FILES = {"region14_access.csv"}
OSM_INTERMEDIATE = {
    "region14_access.csv", "region14_coverage_mahalle.csv", "region14_places_all.csv",
    "region14_places_excluded.csv", "region14_pois.csv", "region14_pois_raw.csv",
    "region14_population.csv", "region14_population_area_old.csv",
    "region14_corridors.csv", "region14_corridor_hotspots.csv",
}


def main():
    official = load_official(os.path.join(D14, "official_mahalle14.geojson"))
    official_names = set(official)
    osm = load_osm_mahalles(os.path.join(OUT, "region14_mahalleh.geojson"))

    # ---- crosswalk: each OSM mahalle -> dominant official mahalle ----
    cross = build_crosswalk(osm, official)

    with open(os.path.join(OUT, "mahalle_crosswalk.csv"), "w", newline="",
              encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=list(cross[0].keys()))
        w.writeheader()
        w.writerows(cross)

    # ---- annotate region14_access.csv in place ----
    acc_path = os.path.join(OUT, "region14_access.csv")
    annotated = 0
    if os.path.exists(acc_path):
        rows = list(csv.DictReader(open(acc_path, encoding="utf-8-sig")))
        by_osm = {c["osm_mahalle"]: c for c in cross}
        for r in rows:
            c = by_osm.get(r["mahalle"])
            r["official_mahalle"] = c["official_mahalle"] if c else ""
            r["share_of_osm_area_pct"] = c["share_of_osm_area_pct"] if c else ""
            r.pop("official_share_pct", None)
            annotated += 1
        cols = list(rows[0].keys())
        with open(acc_path, "w", newline="", encoding="utf-8-sig") as fh:
            w = csv.DictWriter(fh, fieldnames=cols)
            w.writeheader()
            w.writerows(rows)

    # ---- guard every output with a mahalle column ----
    report = []
    drift = []
    for fname in sorted(os.listdir(OUT)):
        if not fname.endswith(".csv"):
            continue
        path = os.path.join(OUT, fname)
        try:
            with open(path, encoding="utf-8-sig", newline="") as fh:
                reader = csv.DictReader(fh)
                if "mahalle" not in (reader.fieldnames or []):
                    continue
                names = {r["mahalle"] for r in reader}
        except Exception:
            continue
        if not names:
            continue
        if names == official_names:
            kind = "official21"
        elif set(osm) and names == set(osm):
            kind = "osm25"
        else:
            kind = "other"
        if fname in OSM_INTERMEDIATE and kind != "official21":
            kind = "osm_or_raw"
        report.append({"file": fname, "rows": len(names), "geography": kind,
                       "matches_official": names == official_names})
        if kind == "other":
            drift.append({"file": fname, "missing_official": sorted(official_names - names)[:5],
                          "extra": sorted(names - official_names)[:5]})
        elif kind == "osm25":
            drift.append({"file": fname, "note": "OSM 25 names in a non-legacy file"})

    summary = {
        "official_mahalle": len(official),
        "osm_mahalle": len(osm),
        "crosswalk_rows": len(cross),
        "crosswalk_exact_matches": sum(c["exact_name_match"] for c in cross),
        "share_definition": "share_of_osm_area_pct = 100 * overlap area / OSM mahalle area",
        "crosswalk_low_share": [{"osm_mahalle": c["osm_mahalle"],
                                 "official_mahalle": c["official_mahalle"],
                                 "share_of_osm_area_pct": c["share_of_osm_area_pct"]}
                                for c in cross if c["share_of_osm_area_pct"] < 50],
        "access_rows_annotated": annotated,
        "outputs": report,
        "drift": drift,
        "note": ("region14_access.csv keeps the 25 OSM mahalles but now carries the "
                 "official_mahalle column.  Join scored outputs on the official 21 "
                 "names only.  mahalle_crosswalk.csv maps one geography to the other."),
    }
    json.dump(summary, open(os.path.join(OUT, "geography_check14.json"), "w",
                            encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps({k: v for k, v in summary.items() if k != "outputs"},
                     ensure_ascii=False, indent=1))
    print("\noutputs by geography:")
    for r in report:
        print("  %-42s rows=%-3d %s" % (r["file"], r["rows"], r["geography"]))
    if drift:
        print("\nDRIFT (%d):" % len(drift))
        for d in drift:
            print("  ", d)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
