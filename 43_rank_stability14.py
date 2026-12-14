"""Rank stability under different weights.

Takes the normalised components of a composite index and re-ranks the 21
mahalles many times with jittered weights.  For each mahalle it reports the
mean rank, the spread, and how often it stays in the top 5, bottom 5, or within
+/-2 of its mean rank.  A stable rank is a signal; a wide band is noise.

Inputs:
  out14/region14_livability_components.csv + livability14.json (weights)
  out14/region14_culture_trust.csv (four domain scores, if present)

Output:
  out14/region14_rank_stability.csv
  out14/rank_stability14.json
"""
import csv
import json
import os
import sys

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(BASE, "out14")
N_ITER = 2000
SIGMA = 0.35
SEED = 20261214


def read_csv(name):
    path = os.path.join(OUT, name)
    if not os.path.exists(path):
        return []
    return list(csv.DictReader(open(path, encoding="utf-8-sig")))


def num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def stability(names, comps, weights, rng):
    """comps: list of dict(name->value) aligned to names; weights: dict."""
    keys = list(weights)
    base = np.array([weights[k] for k in keys], dtype=float)
    mat = np.array([[comps[n].get(k) for k in keys] for n in names], dtype=float)
    mask = ~np.isnan(mat)
    ranks = {n: [] for n in names}
    for _ in range(N_ITER):
        jitter = base * np.exp(rng.normal(0, SIGMA, size=len(keys)))
        jitter = jitter / jitter.sum()
        w = np.where(mask, jitter, 0.0)
        den = w.sum(axis=1)
        score = np.where(den > 0, (np.nan_to_num(mat) * w).sum(axis=1) / den, -1)
        order = np.argsort(-score)
        rank = np.empty(len(names), dtype=int)
        rank[order] = np.arange(1, len(names) + 1)
        for i, n in enumerate(names):
            ranks[n].append(int(rank[i]))
    out = []
    for n in names:
        r = np.array(ranks[n])
        out.append({
            "mahalle": n,
            "mean_rank": round(float(r.mean()), 1),
            "sd_rank": round(float(r.std()), 2),
            "min_rank": int(r.min()),
            "max_rank": int(r.max()),
            "p_top5_pct": round(float((r <= 5).mean() * 100), 1),
            "p_bottom5_pct": round(float((r >= len(names) - 4).mean() * 100), 1),
            "p_within_2_pct": round(float((np.abs(r - r.mean()) <= 2).mean() * 100), 1),
        })
    out.sort(key=lambda x: x["mean_rank"])
    return out


def main():
    rng = np.random.default_rng(SEED)
    results = {}

    # ---- livability ----
    comp_rows = read_csv("region14_livability_components.csv")
    lv = {}
    lv_path = os.path.join(OUT, "livability14.json")
    if os.path.exists(lv_path):
        lv = json.load(open(lv_path, encoding="utf-8"))
    weights = lv.get("weights")
    if comp_rows and weights:
        names = [r["mahalle"] for r in comp_rows]
        comps = {r["mahalle"]: {k: num(v) for k, v in r.items() if k != "mahalle"}
                 for r in comp_rows}
        results["livability"] = stability(names, comps, weights, rng)

    # ---- culture trust (four domains) ----
    ct = read_csv("region14_culture_trust.csv")
    if ct:
        cols = list(ct[0].keys())
        # the four domain scores are stored as <domain>_score_available
        domain_cols = [c for c in cols if c.endswith("_score_available")]
        if len(domain_cols) >= 3:
            names = [r["mahalle"] for r in ct]
            comps = {r["mahalle"]: {c: num(r.get(c)) for c in domain_cols} for r in ct}
            w = {c: 1.0 for c in domain_cols}
            results["culture_trust"] = stability(names, comps, w, rng)
            results["_culture_trust_columns"] = domain_cols

    if not results:
        print("No composite components found.  Run 34_livability14.py first.")
        return 2

    # write the main (livability) table; culture trust separately
    for key in ("livability", "culture_trust"):
        if key not in results:
            continue
        rows = results[key]
        fname = ("region14_rank_stability.csv" if key == "livability"
                 else "region14_rank_stability_culture.csv")
        with open(os.path.join(OUT, fname), "w", newline="", encoding="utf-8-sig") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)

    summary = {
        "iterations": N_ITER,
        "weight_jitter_sigma": SIGMA,
        "note": ("Each iteration multiplies every weight by exp(N(0,sigma)), "
                 "renormalises, and re-ranks.  p_within_2_pct near 100 means the "
                 "rank is robust.  Low values mean the rank is noise."),
        "livability_most_stable": results.get("livability", [])[:5],
        "livability_least_stable": sorted(
            results.get("livability", []),
            key=lambda x: x["p_within_2_pct"])[:5] if results.get("livability") else [],
    }
    if "culture_trust" in results:
        summary["culture_trust_columns"] = results.get("_culture_trust_columns")
        summary["culture_trust_most_stable"] = results["culture_trust"][:5]
    json.dump(summary, open(os.path.join(OUT, "rank_stability14.json"), "w",
                            encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps({k: v for k, v in summary.items()
                      if k not in ("livability_most_stable", "livability_least_stable",
                                   "culture_trust_most_stable")},
                     ensure_ascii=False, indent=1))
    if results.get("livability"):
        print("\nlivability rank stability (most stable first):")
        for r in results["livability"]:
            print("  %-18s mean=%5.1f sd=%4.2f within2=%5.1f%%"
                  % (r["mahalle"], r["mean_rank"], r["sd_rank"], r["p_within_2_pct"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
