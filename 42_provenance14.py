"""Provenance and confidence ledger for every indicator.

Reads out14/indicator_matrix.csv and writes one ledger row per indicator with
source, year, method, grade (measured / proxy / estimated / needed) and the
file+column that currently holds it.  The composite indices J1-J4 are appended
as `estimated` because they are min-max combinations of other rows.

Output:
  out14/indicator_provenance.csv
  out14/indicator_provenance.md   (counts by grade + table)
"""
import csv
import json
import os
from collections import Counter

BASE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(BASE, "out14")

OFFICIAL_HINTS = ("census", "سرشماری", "official", "شهرداری", "data.tehran",
                  "مرکز آمار", "وزارت", "بهداشت", "آموزش", "پلیس")


def grade(status, source):
    s = (status or "").strip().lower()
    src = (source or "").lower()
    if s == "needed":
        return "needed"
    if s == "proxy":
        return "proxy"
    # status current
    if any(h in src for h in OFFICIAL_HINTS):
        return "measured"
    return "proxy"


def year(source, status):
    src = (source or "").lower()
    if "1395" in src:
        return "1395"
    if "1400" in src or "1402" in src or "1403" in src:
        return "1400-1403"
    if "osm" in src or "this project" in src or "openstreetmap" in src:
        return "2025 (OSM)"
    if status == "needed":
        return "needed"
    return ""


def method(source, status, column):
    s = (status or "").lower()
    if s == "needed":
        return "not computed: source not yet obtained"
    if s == "proxy":
        return "proxy from OSM/model; see current column"
    return "counted or aggregated from source"


BASE_ROWS = [
    ("Base", "Population", "Population", "person",
     "Official mahalle population table (data.tehran.ir)", "region14_access_official.csv",
     "population", "measured", "joined official table", "~1395"),
    ("Base", "Area", "Mahalle area", "km2",
     "Official mahalle boundary", "region14_access_official.csv",
     "area_km2", "measured", "polygon area", "~1395"),
]

COMPOSITES = [
    ("Composite", "Livability", "J1 livability index",
     "This project: 34_livability14.py", "region14_livability.csv",
     "livability_index", "estimated", "weighted min-max of 13 normalised components", "2025"),
    ("Composite", "Equity", "J2 spatial equity deviation",
     "This project: 34_livability14.py", "region14_livability.csv",
     "equity_deviation", "estimated", "deviation of component mean from 50", "2025"),
    ("Composite", "Investment", "J3 investment priority",
     "This project: 34_livability14.py", "region14_livability.csv",
     "investment_priority", "estimated", "service gap x population / 100", "2025"),
    ("Composite", "Vulnerability", "J4 vulnerability index",
     "This project: 34_livability14.py", "region14_livability.csv",
     "vulnerability_index", "estimated", "mean of heat, flood, fault, low green, low permeability", "2025"),
]


def main():
    path = os.path.join(OUT, "indicator_matrix.csv")
    if not os.path.exists(path):
        print("Missing", path, "- run 37_indicator_matrix.py first")
        return 2
    rows = list(csv.DictReader(open(path, encoding="utf-8-sig")))

    ledger = []
    for r in rows:
        g = grade(r.get("status"), r.get("source"))
        ledger.append({
            "construct": r.get("construct", ""),
            "domain": r.get("domain", ""),
            "indicator": r.get("indicator", ""),
            "measure": r.get("measure", ""),
            "source": r.get("source", ""),
            "year": year(r.get("source"), r.get("status")),
            "method": method(r.get("source"), r.get("status"), r.get("current_column")),
            "grade": g,
            "file": r.get("current_file", ""),
            "column": r.get("current_column", ""),
            "status": r.get("status", ""),
            "direction": r.get("direction", ""),
            "weight": r.get("weight", ""),
            "data_reference": r.get("data_reference", ""),
        })
    for c in BASE_ROWS:
        ledger.append({
            "construct": c[0], "domain": c[1], "indicator": c[2], "measure": c[3],
            "source": c[4], "year": c[9], "method": c[8], "grade": c[7],
            "file": c[5], "column": c[6], "status": "current", "direction": "+",
            "weight": "", "data_reference": "",
        })
    for c in COMPOSITES:
        ledger.append({
            "construct": c[0], "domain": c[1], "indicator": c[2], "measure": "",
            "source": c[3], "year": c[8], "method": c[7], "grade": c[6],
            "file": c[4], "column": c[5], "status": "estimated", "direction": "+",
            "weight": "", "data_reference": "",
        })

    fields = list(ledger[0].keys())
    with open(os.path.join(OUT, "indicator_provenance.csv"), "w", newline="",
              encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        w.writerows(ledger)

    counts = Counter(r["grade"] for r in ledger)
    by_domain = {}
    for r in ledger:
        d = by_domain.setdefault(r["domain"], Counter())
        d[r["grade"]] += 1

    lines = ["# Provenance and confidence ledger", "",
             "Grades: **measured** = counted from an official/census source; "
             "**proxy** = OSM or model approximation; **estimated** = min-max composite; "
             "**needed** = source not yet obtained.", "",
             "## Counts by grade", "", "| grade | indicators |", "|---|---:|"]
    for g in ("measured", "proxy", "estimated", "needed"):
        lines.append("| %s | %d |" % (g, counts.get(g, 0)))
    lines += ["", "## Counts by domain", "",
              "| domain | measured | proxy | estimated | needed |", "|---|---:|---:|---:|---:|"]
    for d in sorted(by_domain):
        c = by_domain[d]
        lines.append("| %s | %d | %d | %d | %d |" % (
            d, c.get("measured", 0), c.get("proxy", 0), c.get("estimated", 0), c.get("needed", 0)))
    lines += ["", "## Indicators", "",
              "| domain | indicator | grade | source | year | file | column |",
              "|---|---|---|---|---|---|---|"]
    for r in ledger:
        lines.append("| %s | %s | %s | %s | %s | %s | %s |" % (
            r["domain"], r["indicator"], r["grade"], r["source"], r["year"],
            r["file"], r["column"]))
    open(os.path.join(OUT, "indicator_provenance.md"), "w", encoding="utf-8").write(
        "\n".join(lines) + "\n")

    summary = {
        "indicators": len(ledger),
        "by_grade": dict(counts),
        "by_domain": {d: dict(c) for d, c in by_domain.items()},
        "note": ("Higher grade = closer to a direct count.  Proxy and estimated rows "
                 "must be read as relative, not absolute."),
    }
    json.dump(summary, open(os.path.join(OUT, "provenance14.json"), "w",
                            encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps(summary["by_grade"], ensure_ascii=False, indent=1))
    print("rows:", len(ledger))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
