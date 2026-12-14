"""Social structure per official mahalle from WorldPop age/sex model.

WorldPop has no census block data for Tehran, but it publishes open age and sex
estimates on a 100 m grid. This script asks the WorldPop API for each official
mahalle: the age pyramid, the dependency ratios and the preset groups
(children, school age, seniors, women 15-49). The API totals are lower than the
official mahalle populations, so only the shares are used and then scaled to the
official population of each mahalle. Household counts are not in WorldPop; they
are estimated with the district average household size (3.2 persons) and are
marked as estimated.

Output:
  out14/region14_social.csv   one row per official mahalle
  out14/social14.json         district totals and notes
"""
import csv
import json
import os
import time

import requests
from shapely.geometry import shape

BASE = os.path.dirname(os.path.abspath(__file__))
D14 = os.path.join(BASE, "data14")
OUT = os.path.join(BASE, "out14")
CACHE = os.path.join(D14, "worldpop_social_raw.json")
YEAR = 2016
AVG_HH_SIZE = 3.2


def load_official():
    bd = json.load(open(os.path.join(D14, "official_mahalle14.geojson")))
    pop = {r["mahalle"]: int(r["population_table"])
           for r in csv.DictReader(open(os.path.join(OUT, "region14_population_grid.csv"),
                                        encoding="utf-8-sig"))}
    out = []
    for f in bd["features"]:
        p = f["properties"]
        name = p["name"]
        g = shape(f["geometry"])
        out.append({"name": name, "population": pop.get(name, p.get("population") or 0),
                    "geom": g, "area_km2": g.area * 111320.0 * 111320.0 * 0.85 / 1e6})
    return out


def wp_post(endpoint, geom):
    body = {"geojson": geom.__geo_interface__, "year": YEAR}
    if endpoint == "groups":
        body["groups"] = ["under_5", "age_5_14", "age_65_plus", "women_15_49"]
    for attempt in range(3):
        try:
            r = requests.post("https://api.worldpop.org/v3/" + endpoint,
                              json=body, timeout=120)
            if r.status_code == 429:
                time.sleep(10)
                continue
            r.raise_for_status()
            return r.json()
        except Exception as e:
            print("  retry", endpoint, e, flush=True)
            time.sleep(5)
    raise RuntimeError("WorldPop request failed: " + endpoint)


def main():
    official = load_official()
    cached = {}
    if os.path.exists(CACHE):
        cached = json.load(open(CACHE))

    rows = []
    raw_all = {}
    for o in sorted(official, key=lambda x: -x["population"]):
        name = o["name"]
        print("processing", name, flush=True)
        if name in cached:
            raw = cached[name]
        else:
            raw = {
                "agesex": wp_post("agesex", o["geom"]),
                "indicators": wp_post("indicators", o["geom"]),
                "groups": wp_post("groups", o["geom"]),
            }
            cached[name] = raw
            json.dump(cached, open(CACHE, "w"), ensure_ascii=False, indent=1)
            time.sleep(1.2)
        raw_all[name] = raw

        wp_total = raw["agesex"].get("total_population") or 1.0
        factor = o["population"] / wp_total if wp_total else 1.0
        ind = raw["indicators"]
        groups = {g["name"]: g for g in raw["groups"].get("groups", [])}
        shares = ind.get("shares", {})
        dep = ind.get("dependency_ratio", {})

        def grp_pop(key):
            g = groups.get(key)
            if not g:
                return 0.0
            return g.get("population", 0.0) * factor

        under5 = grp_pop("under_5")
        school = grp_pop("age_5_14")
        seniors = grp_pop("age_65_plus")
        women1549 = grp_pop("women_15_49")
        child15 = o["population"] * shares.get("under_15", 0.0)
        adult = o["population"] * shares.get("age_15_64", 0.0)
        senior = o["population"] * shares.get("age_65_plus", 0.0)

        rows.append({
            "mahalle": name,
            "area_km2": round(o["area_km2"], 3),
            "population": o["population"],
            "population_worldpop_model": round(wp_total),
            "scale_factor": round(factor, 3),
            "median_age": ind.get("median_age"),
            "sex_ratio": ind.get("sex_ratio"),
            "dependency_ratio_total": dep.get("total"),
            "dependency_ratio_young": dep.get("young"),
            "dependency_ratio_old": dep.get("old"),
            "aging_index": ind.get("aging_index"),
            "child_woman_ratio": ind.get("child_woman_ratio"),
            "under_5": round(under5),
            "age_5_14": round(school),
            "under_15": round(child15),
            "age_15_64": round(adult),
            "age_65_plus": round(senior),
            "women_15_49": round(women1549),
            "child_share_pct": round(shares.get("under_15", 0) * 100, 1),
            "working_age_share_pct": round(shares.get("age_15_64", 0) * 100, 1),
            "senior_share_pct": round(shares.get("age_65_plus", 0) * 100, 1),
            "vulnerable_share_pct": round((shares.get("under_15", 0) +
                                          shares.get("age_65_plus", 0)) * 100, 1),
            "households_estimated": round(o["population"] / AVG_HH_SIZE),
            "persons_per_household_assumed": AVG_HH_SIZE,
        })

    rows.sort(key=lambda r: -r["population"])
    with open(os.path.join(OUT, "region14_social.csv"), "w", newline="",
              encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    total = sum(r["population"] for r in rows)
    summary = {
        "source": "WorldPop Global2 R2025A age and sex structures",
        "year_used": YEAR,
        "reason_year": "Official mahalle populations are from the Tehran municipality table (~1395/2016).",
        "official_population_total": total,
        "mahalle_count": len(rows),
        "avg_household_size_assumed": AVG_HH_SIZE,
        "households_estimated_total": sum(r["households_estimated"] for r in rows),
        "district_median_age": round(sum(r["median_age"] * r["population"] for r in rows) / total, 1),
        "district_child_share_pct": round(sum(r["under_15"] for r in rows) / total * 100, 1),
        "district_senior_share_pct": round(sum(r["age_65_plus"] for r in rows) / total * 100, 1),
        "most_elderly": sorted(rows, key=lambda r: -r["senior_share_pct"])[:5],
        "most_children": sorted(rows, key=lambda r: -r["child_share_pct"])[:5],
        "highest_dependency": sorted(rows, key=lambda r: -(r["dependency_ratio_total"] or 0))[:5],
        "note": ("Age structure comes from the WorldPop model, not from a census. "
                 "WorldPop derives age structure from administrative units, so the shares "
                 "are the same for every mahalle in District 14; only the counts differ "
                 "with population. WorldPop totals are lower than the official table, so "
                 "only shares were used and then scaled to the official mahalle population. "
                 "Household counts are estimated with an assumed average household "
                 "size of 3.2 persons; they are not measured."),
    }
    json.dump(summary, open(os.path.join(OUT, "social14.json"), "w"),
              ensure_ascii=False, indent=1)
    print(json.dumps({k: v for k, v in summary.items()
                      if k not in ("most_elderly", "most_children", "highest_dependency")},
                     ensure_ascii=False, indent=1))
    for r in rows[:6]:
        print(r["mahalle"], r["median_age"], r["child_share_pct"], r["senior_share_pct"],
              r["dependency_ratio_total"])


if __name__ == "__main__":
    main()
