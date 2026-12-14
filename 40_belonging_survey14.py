"""Felt belonging survey aggregates for the 21 official mahalles of District 14.

Reads a CSV of individual responses (one row per respondent) and aggregates to
mahalle level: mean belonging score, share agreeing, participation rate, sample
size.  The output feeds 38_culture_trust14.py when present.

Usage
  python3 40_belonging_survey14.py data14/belonging_survey.csv

Input columns (flexible names, matched case-insensitively):
  mahalle / mahalle_name / محله
  q6 .. q15  (or any columns whose name starts with q and holds 1..5)
  respondent_id (optional)

Outputs
  out14/region14_belonging_survey.csv   21 rows
  out14/belonging_survey14.json         sample sizes, coverage
"""
import csv
import json
import os
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
D14 = os.path.join(BASE, "data14")
OUT = os.path.join(BASE, "out14")
MAHALLE = os.path.join(D14, "official_mahalle14.geojson")

BELONGING_QS = ["q6", "q7", "q8", "q9", "q10", "q11", "q12"]
PARTICIPATION_Q = "q10"
EXPERIENCE_QS = ["q13", "q14", "q15"]


def norm(text):
    return str(text).strip().replace("\u200c", " ").lower()


def find_col(columns, *aliases):
    normed = {c: norm(c) for c in columns}
    for alias in aliases:
        a = norm(alias)
        for c, n in normed.items():
            if n == a:
                return c
    for alias in aliases:
        a = norm(alias)
        for c, n in normed.items():
            if a in n:
                return c
    return None


def number(v):
    if v is None or v == "":
        return None
    try:
        return float(str(v).strip().replace(",", ""))
    except ValueError:
        return None


def main():
    if len(sys.argv) < 2:
        print("Give the survey CSV: python3 40_belonging_survey14.py <file>")
        return 2
    path = sys.argv[1]
    if not os.path.exists(path):
        print("File not found:", path)
        return 2

    import json as _j
    features = _j.load(open(MAHALLE, encoding="utf-8"))["features"]
    names = [f["properties"]["name"] for f in features]

    with open(path, encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        rows = list(reader)
        columns = reader.fieldnames or []
    if not rows:
        print("Empty survey file")
        return 2

    col_mahalle = find_col(columns, "mahalle", "mahalle_name", "mahalle_official",
                           "محله", "نام محله")
    if not col_mahalle:
        print("ERROR: mahalle column not found. Columns:", columns)
        return 2

    # detect question columns: q6..q15 (or any q-prefixed)
    qcols = {}
    for c in columns:
        n = norm(c)
        if n.startswith("q"):
            qcols[n] = c
    print("question columns found:", sorted(qcols), flush=True)

    def qnum(name):
        # normalise q6 -> q6
        return name

    agg = {n: {"scores": [], "participation": [], "experience": [],
               "n": 0} for n in names}
    unmatched = 0
    for r in rows:
        m = str(r.get(col_mahalle, "")).strip()
        # match to official name (exact, then substring)
        target = None
        if m in agg:
            target = m
        else:
            for n in names:
                if m and (m in n or n in m):
                    target = n
                    break
        if target is None:
            unmatched += 1
            continue
        a = agg[target]
        a["n"] += 1
        vals = []
        for q in BELONGING_QS:
            qc = qcols.get(q)
            if qc:
                v = number(r.get(qc))
                if v is not None:
                    vals.append(v)
        if vals:
            a["scores"].append(sum(vals) / len(vals))
        if PARTICIPATION_Q in qcols:
            v = number(r.get(qcols[PARTICIPATION_Q]))
            if v is not None:
                a["participation"].append(1 if v >= 4 else 0)
        ev = []
        for q in EXPERIENCE_QS:
            qc = qcols.get(q)
            if qc:
                v = number(r.get(qc))
                if v is not None:
                    ev.append(v)
        if ev:
            a["experience"].append(sum(ev) / len(ev))

    result = []
    for name in names:
        a = agg[name]
        n = a["n"]
        mean_score = (sum(a["scores"]) / len(a["scores"])) if a["scores"] else None
        felt = round((mean_score - 1) / 4 * 100, 1) if mean_score is not None else None
        pct_agree = (round(sum(1 for s in a["scores"] if s >= 4) / len(a["scores"]) * 100, 1)
                    if a["scores"] else None)
        part_rate = (round(sum(a["participation"]) / len(a["participation"]) * 100, 1)
                     if a["participation"] else None)
        exp_score = (round((sum(a["experience"]) / len(a["experience"]) - 1) / 4 * 100, 1)
                    if a["experience"] else None)
        result.append({
            "mahalle": name,
            "n_respondents": n,
            "felt_belonging_score": felt,
            "felt_belonging_pct_agree": pct_agree,
            "felt_participation_pct": part_rate,
            "experience_score": exp_score,
        })

    os.makedirs(OUT, exist_ok=True)
    out_csv = os.path.join(OUT, "region14_belonging_survey.csv")
    fields = ["mahalle", "n_respondents", "felt_belonging_score",
              "felt_belonging_pct_agree", "felt_participation_pct", "experience_score"]
    with open(out_csv, "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        w.writerows(result)

    summary = {
        "source_file": os.path.relpath(path, BASE),
        "respondents_total": sum(r["n_respondents"] for r in result),
        "mahalle_count": len(result),
        "mahalles_with_n_ge_30": sum(1 for r in result if r["n_respondents"] >= 30),
        "unmatched_rows": unmatched,
        "min_n": min(r["n_respondents"] for r in result),
        "max_n": max(r["n_respondents"] for r in result),
    }
    json.dump(summary, open(os.path.join(OUT, "belonging_survey14.json"), "w",
                            encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    print("wrote", os.path.relpath(out_csv, BASE))
    return 0


if __name__ == "__main__":
    sys.exit(main())
PY