"""Composite livability, equity, investment priority and vulnerability indices: District 14.

Combines the indicators already produced (access, services, green, walkability,
environment, hazard, quality, density, building stock, transit) into four
composite indices per official mahalle. All inputs are min-max normalised across
the 21 mahalles, so the result is relative to District 14, not an absolute
standard.

Output:
  out14/region14_livability.csv   one row per official mahalle
  out14/livability14.json         weights and notes
"""
import csv
import json
import math
import os
from collections import defaultdict

BASE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(BASE, "out14")

M_LAT = 111320.0


def load_csv(name):
    with open(os.path.join(OUT, name), encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def num(v):
    if v is None or v == "" :
        return None
    try:
        return float(v)
    except (ValueError, TypeError):
        return None


def minmax(vals):
    lo = min(v for v in vals if v is not None)
    hi = max(v for v in vals if v is not None)
    if hi - lo == 0:
        return [50.0 if v is not None else None for v in vals]
    out = []
    for v in vals:
        if v is None:
            out.append(None)
        else:
            out.append((v - lo) / (hi - lo) * 100.0)
    return out


# ---------- load inputs ----------
mah = {r["mahalle"]: r for r in load_csv("region14_population_grid.csv")}
# population grid has mahalle + population_table
# use official mahalle list from any csv
base_rows = load_csv("region14_services.csv")
names = [r["mahalle"] for r in base_rows]
pop = {r["mahalle"]: float(r["population"]) for r in base_rows}
area = {r["mahalle"]: float(r["area_km2"]) for r in base_rows}

# helper to get a dict mahalle->value from a csv
def get(csvname, col):
    d = {}
    for r in load_csv(csvname):
        v = num(r.get(col))
        d[r["mahalle"]] = v
    return d

# walkability
walk = {r["mahalle"]: r for r in load_csv("region14_walkability.csv")}
walk_score = {n: num(walk[n]["walk_score"]) for n in names}
retail = {n: num(walk[n]["retail_pois_per_km2"]) for n in names}

# green
green = {r["mahalle"]: r for r in load_csv("region14_green.csv")} if os.path.exists(os.path.join(OUT, "region14_green.csv")) else {}
# region14_green may not have per-mahalle? check
green_csv = "region14_green.csv"
green_rows = load_csv(green_csv) if os.path.exists(os.path.join(OUT, green_csv)) else []
green_per_person = {}
for r in green_rows:
    # find a green per person column
    for c in r:
        if "per_person" in c or "m2_per" in c:
            green_per_person[r["mahalle"]] = num(r[c])
            break
if not green_per_person:
    # fallback: services has green_m2_per_person? no. Try density? use 0
    green_per_person = {n: None for n in names}

# services beyond percentages
svc = {r["mahalle"]: r for r in load_csv("region14_services.csv")}
# average beyond_pct across the 6 services
svc_beyond = {}
for n in names:
    vals = []
    for key in ("school", "health", "bakery", "daily", "park", "transit"):
        v = num(svc[n].get(f"{key}_beyond_pct"))
        if v is not None:
            vals.append(v)
    svc_beyond[n] = (sum(vals) / len(vals)) if vals else None

# environment
env = {r["mahalle"]: r for r in load_csv("region14_environment.csv")}
perm = {n: num(env[n]["permeable_pct"]) for n in names}
heat = {n: num(env[n]["heat_risk_proxy"]) for n in names}
noise = {n: num(env[n]["noise_proxy_0_100"]) for n in names}

# hazard
hz = {r["mahalle"]: r for r in load_csv("region14_hazard.csv")}
fault = {n: num(hz[n]["nearest_fault_m"]) for n in names}
flood = {n: num(hz[n]["flood_risk_proxy"]) for n in names}
fire = {n: num(hz[n]["nearest_fire_station_m"]) for n in names}

# quality
ql = {r["mahalle"]: r for r in load_csv("region14_quality.csv")}
bizdiv = {n: num(ql[n]["business_diversity_1_minus_hhi"]) for n in names}
osmcomp = {n: num(ql[n]["osm_completeness_ratio"]) for n in names}

# density
dens = {r["mahalle"]: r for r in load_csv("region14_density.csv")} if os.path.exists(os.path.join(OUT, "region14_density.csv")) else {}
netdens = {}
for n in names:
    if n in dens:
        # find net density col
        for c in dens[n]:
            if "net" in c.lower() and "dens" in c.lower():
                netdens[n] = num(dens[n][c]); break
    if n not in netdens:
        netdens[n] = None

# transit detail
td = {r["mahalle"]: r for r in load_csv("region14_transit_detail.csv")}
metro_cov = {}
for n in names:
    # residents within 800m pct
    v = num(td[n].get("residents_within_800m_metro_pct"))
    metro_cov[n] = v

# street quality (footway share)
sq = {r["mahalle"]: r for r in load_csv("region14_street_quality.csv")}
foot = {n: num(sq[n]["footway_share_pct"]) for n in names}
lit = {n: num(sq[n]["lit_pct_of_road"]) for n in names}

# landuse mix
lm = {r["mahalle"]: r for r in load_csv("region14_landuse_mix.csv")}
mix = {n: num(lm[n]["landuse_mix_index"]) for n in names}

# ---------- normalise (higher = better) ----------
# for "bad" indicators, invert
def invert(d):
    return {k: (None if v is None else 100.0 - v) for k, v in d.items()}

walk_n = minmax([walk_score[n] for n in names])
perm_n = minmax([perm[n] for n in names])
heat_good = invert(heat)
heat_n = minmax([heat_good[n] for n in names])
noise_good = invert(noise)
noise_n = minmax([noise_good[n] for n in names])
flood_good = invert(flood)
flood_n = minmax([flood_good[n] for n in names])
fault_n = minmax([fault[n] for n in names])  # farther fault = better (less seismic risk)
fire_good = invert(fire)
fire_n = minmax([fire_good[n] for n in names])
svc_good = invert(svc_beyond)
svc_n = minmax([svc_good[n] for n in names])
biz_n = minmax([bizdiv[n] for n in names])
mix_n = minmax([mix[n] for n in names])
foot_n = minmax([foot[n] for n in names])
lit_n = minmax([lit[n] for n in names])
metro_n = minmax([metro_cov[n] for n in names])
green_n = minmax([green_per_person[n] for n in names]) if any(green_per_person[n] is not None for n in names) else [50.0]*len(names)

# map back to dict
def to_dict(arr):
    return {names[i]: arr[i] for i in range(len(names))}

walk_nd = to_dict(walk_n)
perm_nd = to_dict(perm_n)
heat_nd = to_dict(heat_n)
noise_nd = to_dict(noise_n)
flood_nd = to_dict(flood_n)
fault_nd = to_dict(fault_n)
fire_nd = to_dict(fire_n)
svc_nd = to_dict(svc_n)
biz_nd = to_dict(biz_n)
mix_nd = to_dict(mix_n)
foot_nd = to_dict(foot_n)
lit_nd = to_dict(lit_n)
metro_nd = to_dict(metro_n)
green_nd = to_dict(green_n)

# ---------- J1 livability composite ----------
weights = {
    "walk": 0.15,
    "green": 0.12,
    "perm": 0.08,
    "heat": 0.08,
    "flood": 0.08,
    "fault": 0.07,
    "svc": 0.12,
    "metro": 0.08,
    "biz": 0.05,
    "mix": 0.05,
    "foot": 0.04,
    "lit": 0.04,
    "fire": 0.04,
}
total_w = sum(weights.values())

rows = []
comp_rows = []
for n in names:
    comps = {
        "walk": walk_nd[n], "green": green_nd[n], "perm": perm_nd[n],
        "heat": heat_nd[n], "flood": flood_nd[n], "fault": fault_nd[n],
        "svc": svc_nd[n], "metro": metro_nd[n], "biz": biz_nd[n],
        "mix": mix_nd[n], "foot": foot_nd[n], "lit": lit_nd[n],
        "fire": fire_nd[n],
    }
    # weighted average, skipping None
    num_ = 0.0; den = 0.0
    for k, w in weights.items():
        v = comps[k]
        if v is not None:
            num_ += w * v
            den += w
    liv = (num_ / den) if den > 0 else None

    # J2 spatial equity: deviation from district mean of all components avg
    allcomps = [v for v in comps.values() if v is not None]
    mah_mean = (sum(allcomps) / len(allcomps)) if allcomps else None
    district_means = {}
    # compute district mean per component
    # (approx: mean of normalised values = 50 by construction for minmax, so equity = mah_mean - 50)
    equity = (mah_mean - 50.0) if mah_mean is not None else None

    # J3 investment priority: service gap (beyond pct) * population / 1000
    beyond_pct = svc_beyond[n]
    inv = (beyond_pct * pop[n] / 100.0) if beyond_pct is not None else None

    # J4 vulnerability proxy: heat + flood + (100-fault?) + low green + low perm
    # use available: heat risk (high), flood (high), fault closeness (close=high risk), low green, low perm
    vuln_components = []
    if heat[n] is not None: vuln_components.append(heat[n])  # already 0-100 risk
    if flood[n] is not None: vuln_components.append(flood[n])
    if fault[n] is not None:
        # closer fault = higher risk: invert distance (closer -> higher). Use 100 - fault_nd
        vuln_components.append(100.0 - fault_nd[n])
    if green_per_person[n] is not None:
        # low green = high vulnerability: invert green_nd
        vuln_components.append(100.0 - green_nd[n])
    if perm[n] is not None:
        vuln_components.append(100.0 - perm_nd[n])
    vuln = (sum(vuln_components) / len(vuln_components)) if vuln_components else None

    comp_rows.append({"mahalle": n, **comps})
    rows.append({
        "mahalle": n,
        "area_km2": round(area[n], 3),
        "population": int(pop[n]),
        "livability_index": round(liv, 1) if liv is not None else "",
        "equity_deviation": round(equity, 1) if equity is not None else "",
        "investment_priority": round(inv, 0) if inv is not None else "",
        "vulnerability_index": round(vuln, 1) if vuln is not None else "",
        "walk_score": round(walk_score[n], 1) if walk_score[n] is not None else "",
        "green_m2_per_person": round(green_per_person[n], 1) if green_per_person[n] is not None else "",
        "service_beyond_pct_avg": round(svc_beyond[n], 1) if svc_beyond[n] is not None else "",
        "heat_risk": round(heat[n], 1) if heat[n] is not None else "",
        "flood_risk": round(flood[n], 1) if flood[n] is not None else "",
        "nearest_fault_m": round(fault[n]) if fault[n] is not None else "",
    })

with open(os.path.join(OUT, "region14_livability_components.csv"), "w", newline="",
          encoding="utf-8-sig") as f:
    w = csv.DictWriter(f, fieldnames=list(comp_rows[0].keys()))
    w.writeheader()
    w.writerows(comp_rows)

rows.sort(key=lambda r: -(r["livability_index"] if r["livability_index"] != "" else -1))

with open(os.path.join(OUT, "region14_livability.csv"), "w", newline="",
          encoding="utf-8-sig") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
    w.writeheader()
    w.writerows(rows)

summary = {
    "official_mahalle": len(rows),
    "population": int(sum(pop[n] for n in names)),
    "weights": weights,
    "weight_total": round(total_w, 3),
    "top_livability": [{"mahalle": r["mahalle"], "livability_index": r["livability_index"]}
                       for r in rows[:5]],
    "bottom_livability": [{"mahalle": r["mahalle"], "livability_index": r["livability_index"]}
                          for r in rows[-5:]],
    "highest_vulnerability": sorted(rows, key=lambda r: -(r["vulnerability_index"] if r["vulnerability_index"] != "" else 0))[:5],
    "highest_investment_priority": sorted(rows, key=lambda r: -(r["investment_priority"] if r["investment_priority"] != "" else 0))[:5],
    "note": ("Composite indices are relative to District 14 (min-max normalised). "
             "J4 vulnerability uses proxies (heat, flood, fault proximity, low green, "
             "low permeability) because census age/household data are not available. "
             "Green per person may be empty if region14_green.csv lacks the column."),
}
json.dump(summary, open(os.path.join(OUT, "livability14.json"), "w"),
          ensure_ascii=False, indent=1)
print(json.dumps({k: v for k, v in summary.items()
                  if k not in ("top_livability", "bottom_livability",
                               "highest_vulnerability", "highest_investment_priority")},
                 ensure_ascii=False, indent=1))
for r in rows[:6]:
    print(r["mahalle"], r["livability_index"], r["vulnerability_index"],
          r["investment_priority"])
