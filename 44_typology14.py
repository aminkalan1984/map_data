"""Mahalle typology for District 14.

Groups the 21 official mahalles by profile with k-means on standardised
features, then names each group from its distinguishing traits.  Life-style
features (owner vs renter, age) are not in the block tables yet, so the types
use the available proxies: density, walk score, green, vulnerability, modelled
median age, small units, metro coverage, land-use mix and business diversity.

Output:
  out14/region14_typology.csv
  out14/typology14.json
"""
import csv
import json
import os
import sys

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(BASE, "out14")
SEED = 20261214

# feature -> (file, column)
FEATURES = {
    "pop_density": ("region14_services.csv", "pop_density_km2"),
    "walk_score": ("region14_walkability.csv", "walk_score"),
    "green_m2_person": ("region14_green.csv", "green_m2_per_person"),
    "service_gap": ("region14_livability.csv", "service_beyond_pct_avg"),
    "vulnerability": ("region14_livability.csv", "vulnerability_index"),
    "small_units": ("region14_building_stock.csv", "buildings_under_50m2_pct"),
    "landuse_mix": ("region14_landuse_mix.csv", "landuse_mix_index"),
    "lit_roads": ("region14_street_quality.csv", "lit_pct_of_road"),
    "metro_800m": ("region14_transit_detail.csv", "residents_within_800m_metro_pct"),
}


def load(name):
    path = os.path.join(OUT, name)
    if not os.path.exists(path):
        return {}
    return {r["mahalle"]: r for r in csv.DictReader(open(path, encoding="utf-8-sig"))}


def num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def kmeans(X, k, rng, restarts=20):
    best = None
    for _ in range(restarts):
        idx = rng.choice(len(X), size=k, replace=False)
        C = X[idx].copy()
        for _ in range(200):
            d = ((X[:, None, :] - C[None, :, :]) ** 2).sum(axis=2)
            lab = d.argmin(axis=1)
            newC = np.array([X[lab == j].mean(axis=0) if (lab == j).any() else C[j]
                             for j in range(k)])
            if np.allclose(newC, C):
                break
            C = newC
        d = ((X[:, None, :] - C[None, :, :]) ** 2).sum(axis=2)
        lab = d.argmin(axis=1)
        inertia = d[np.arange(len(X)), lab].sum()
        if best is None or inertia < best[0]:
            best = (inertia, lab.copy(), C.copy())
    return best[1], best[2]


def silhouette(X, lab):
    n = len(X)
    if len(set(lab)) < 2:
        return -1.0
    s = []
    for i in range(n):
        d = np.sqrt(((X - X[i]) ** 2).sum(axis=1))
        own = lab == lab[i]
        a = d[own].sum() / max(own.sum() - 1, 1)
        b = min(d[lab == j].mean() for j in set(lab) if j != lab[i])
        s.append((b - a) / max(a, b) if max(a, b) else 0.0)
    return float(np.mean(s))


def label_cluster(centroid, fnames):
    z = dict(zip(fnames, centroid))
    traits = []
    if z.get("pop_density", 0) > 0.3 and z.get("walk_score", 0) > 0.2:
        traits.append("compact walkable")
    if z.get("green_m2_person", 0) > 0.3:
        traits.append("green")
    if z.get("vulnerability", 0) > 0.3:
        traits.append("high vulnerability")
    if z.get("small_units", 0) > 0.3:
        traits.append("small units")
    if z.get("metro_800m", 0) > 0.3:
        traits.append("metro-served")
    if z.get("service_gap", 0) > 0.3:
        traits.append("service-poor")
    if z.get("lit_roads", 0) > 0.3:
        traits.append("lit streets")
    if z.get("landuse_mix", 0) > 0.3:
        traits.append("mixed use")
    if z.get("walk_score", 0) < -0.3:
        traits.append("low walkability")
    if z.get("green_m2_person", 0) < -0.3:
        traits.append("little green")
    return ", ".join(traits) if traits else "mixed middle"


def main():
    rng = np.random.default_rng(SEED)
    tables = {k: load(v[0]) for k, v in FEATURES.items()}
    name_sets = [set(t) for t in tables.values() if t]
    common = set.intersection(*name_sets) if name_sets else set()
    if not common:
        print("No common mahalle set.  Run the input scripts first.")
        return 2
    names = sorted(common)
    fnames = list(FEATURES)

    raw = []
    for n in names:
        row = []
        for k, (fname, col) in FEATURES.items():
            row.append(num(tables[k][n].get(col)))
        raw.append(row)
    raw = np.array(raw, dtype=float)

    # median impute, winsorise to [p05,p95], robust scale (median / IQR)
    for j in range(raw.shape[1]):
        col = raw[:, j]
        if np.isnan(col).any():
            col[np.isnan(col)] = np.nanmedian(col)
        lo, hi = np.percentile(col, [5, 95])
        raw[:, j] = np.clip(col, lo, hi)
    med = np.median(raw, axis=0)
    q1, q3 = np.percentile(raw, [25, 75], axis=0)
    scale = q3 - q1
    scale[scale == 0] = 1.0
    X = (raw - med) / scale

    scored = []
    for k in (3, 4, 5):
        lab, C = kmeans(X, k, rng)
        sil = silhouette(X, lab)
        sizes = [int((lab == j).sum()) for j in range(k)]
        scored.append((sil, k, lab, C, sizes))
    valid = [s for s in scored if min(s[4]) >= 3 and max(s[4]) <= 0.6 * len(names)]
    if not valid:
        valid = [s for s in scored if min(s[4]) >= 3] or scored
    sil, k, lab, C, sizes = max(valid, key=lambda s: s[0])

    rows = []
    for i, n in enumerate(names):
        rows.append({
            "mahalle": n,
            "cluster": int(lab[i]) + 1,
            "cluster_label": label_cluster(C[lab[i]], fnames),
            **{k: (None if np.isnan(raw[i, j]) else round(raw[i, j], 2))
               for j, k in enumerate(fnames)},
        })
    rows.sort(key=lambda r: (r["cluster"], r["mahalle"]))
    with open(os.path.join(OUT, "region14_typology.csv"), "w", newline="",
              encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    summary = {
        "mahalle_count": len(names),
        "features": fnames,
        "chosen_k": k,
        "silhouette": round(sil, 3),
        "silhouette_by_k": [{"k": s[1], "silhouette": round(s[0], 3),
                             "sizes": s[4]} for s in scored],
        "clusters": {},
        "note": ("Types use available proxies.  Tenure and age from the census blocks "
                 "will sharpen the 'owner/older' vs 'renter/young' split."),
    }
    for j in range(k):
        members = [names[i] for i in range(len(names)) if lab[i] == j]
        summary["clusters"][str(j + 1)] = {
            "label": label_cluster(C[j], fnames),
            "size": len(members),
            "members": members,
            "centroid_z": {f: round(float(C[j][i]), 2) for i, f in enumerate(fnames)},
        }
    json.dump(summary, open(os.path.join(OUT, "typology14.json"), "w",
                            encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps({"chosen_k": k, "silhouette": round(sil, 3),
                      "silhouette_by_k": summary["silhouette_by_k"]},
                     ensure_ascii=False, indent=1))
    for j in range(k):
        c = summary["clusters"][str(j + 1)]
        print("\ncluster %d (%d): %s" % (j + 1, c["size"], c["label"]))
        print("  ", ", ".join(c["members"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
