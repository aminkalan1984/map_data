"""Walkability and 15-minute network isochrone per official mahalle: District 14.

Builds a pedestrian graph from the OSM walkable ways, then for each official
mahalle measures how many residents can be reached within a 15-minute walk
(about 1,200 m along the network). It also builds a native walk-score from
four things already in the repository: intersection density, land-use mix,
retail density and footway share.

Output:
  out14/region14_walkability.csv   one row per official mahalle
  out14/walkability14.json         graph size and notes
"""
import csv
import json
import math
import os
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict

import networkx as nx
from shapely.geometry import Point, shape

BASE = os.path.dirname(os.path.abspath(__file__))
D14 = os.path.join(BASE, "data14")
OUT = os.path.join(BASE, "out14")
TILES = os.path.join(D14, "tiles")
M_LAT = 111320.0
M_LON = 111320.0 * math.cos(math.radians(35.665))
WALK_SPEED_MPS = 1.33
CUTOFF_M = int(WALK_SPEED_MPS * 15 * 60)  # ~1197 m

bd = shape(json.load(open(os.path.join(D14, "boundary_14.geojson")))["geometry"])
official = []
for f in json.load(open(os.path.join(D14, "official_mahalle14.geojson")))["features"]:
    p = f["properties"]
    g = shape(f["geometry"]).intersection(bd)
    if not g.is_empty:
        official.append({"name": p["name"], "population": p["population"] or 0,
                         "geom": g, "area_km2": g.area * M_LAT * M_LON / 1e6})

# ---------- parse tiles ----------
nodes, ways = {}, {}
for fn in sorted(os.listdir(TILES)):
    if not fn.endswith(".osm"):
        continue
    for _ev, el in ET.iterparse(os.path.join(TILES, fn), events=("end",)):
        if el.tag == "node":
            nodes[el.get("id")] = (float(el.get("lon")), float(el.get("lat")),
                                   {c.get("k"): c.get("v") for c in el.findall("tag")})
            el.clear()
        elif el.tag == "way":
            ways[el.get("id")] = ([n.get("ref") for n in el.findall("nd")],
                                  {c.get("k"): c.get("v") for c in el.findall("tag")})
            el.clear()

WALK = {"footway", "path", "pedestrian", "steps", "living_street", "residential",
        "service", "unclassified", "tertiary", "tertiary_link", "secondary",
        "secondary_link", "primary", "primary_link"}


def xy(nid):
    lon, lat = nodes[nid][0], nodes[nid][1]
    return (lon * M_LON, lat * M_LAT)


use = Counter()
walk = []
for wid, (nds, t) in ways.items():
    if t.get("highway") not in WALK:
        continue
    pts = [r for r in nds if r in nodes]
    if len(pts) < 2:
        continue
    walk.append((wid, t.get("name", ""), t["highway"], pts))
    for r in pts:
        use[r] += 1

edges = []
for wid, name, hw, pts in walk:
    chain = []
    acc = 0.0
    for i, nid in enumerate(pts):
        chain.append(nid)
        if i > 0:
            (x1, y1), (x2, y2) = xy(pts[i - 1]), xy(nid)
            acc += math.hypot(x2 - x1, y2 - y1)
        junction = (use[nid] >= 2) or i == 0 or i == len(pts) - 1
        if junction and len(chain) >= 2:
            a, b = chain[0], chain[-1]
            if a != b and acc > 0:
                edges.append((a, b, acc))
            chain = [nid]
            acc = 0.0

G = nx.Graph()
for a, b, w in edges:
    if G.has_edge(a, b) and G[a][b]["weight"] <= w:
        continue
    G.add_edge(a, b, weight=w)
comp = max(nx.connected_components(G), key=len)
G = G.subgraph(comp).copy()
for n in G.nodes:
    G.nodes[n]["x"], G.nodes[n]["y"] = xy(n)
print("graph nodes", G.number_of_nodes(), "edges", G.number_of_edges(), flush=True)

# node -> mahalle (for population assignment): nearest node for each cell
cells = json.load(open(os.path.join(OUT, "region14_population_cells.geojson")))["features"]
cell_pop = []
for f in cells:
    g = shape(f["geometry"])
    pt = g.representative_point()
    cell_pop.append((pt.x, pt.y, f["properties"]["pop"]))

# map each cell to nearest graph node
node_coords = {n: (G.nodes[n]["x"], G.nodes[n]["y"]) for n in G.nodes}
cell_node = []
for lon, lat, pop in cell_pop:
    x, y = lon * M_LON, lat * M_LAT
    best, best_d = None, 1e18
    for n, (nx_, ny_) in node_coords.items():
        d = (nx_ - x) ** 2 + (ny_ - y) ** 2
        if d < best_d:
            best, best_d = n, d
    cell_node.append((best, pop))

# population per node
pop_per_node = defaultdict(float)
for n, pop in cell_node:
    pop_per_node[n] += pop
total_pop = sum(p for _, p in cell_node)

# retail pois per mahalle
pois = list(csv.DictReader(open(os.path.join(OUT, "region14_pois.csv"), encoding="utf-8-sig")))
# landuse mix
lm = {}
if os.path.exists(os.path.join(OUT, "region14_landuse_mix.csv")):
    for r in csv.DictReader(open(os.path.join(OUT, "region14_landuse_mix.csv"), encoding="utf-8-sig")):
        lm[r["mahalle"]] = r
# street quality
sq = {}
if os.path.exists(os.path.join(OUT, "region14_street_quality.csv")):
    for r in csv.DictReader(open(os.path.join(OUT, "region14_street_quality.csv"), encoding="utf-8-sig")):
        sq[r["mahalle"]] = r

# intersections per km2 already in sq; footway share too.
def minmax(vals):
    lo, hi = min(vals), max(vals)
    if hi - lo == 0:
        return [50.0 for _ in vals]
    return [(v - lo) / (hi - lo) * 100 for v in vals]

inter_vals = [float(sq.get(o["name"], {}).get("intersections_per_km2", 0) or 0) for o in official]
foot_vals = [float(sq.get(o["name"], {}).get("footway_share_pct", 0) or 0) for o in official]
mix_vals = [float(lm.get(o["name"], {}).get("landuse_mix_index", 0) or 0) for o in official]
# retail density: pois per km2
retail_counts = []
for o in official:
    c = sum(1 for p in pois if o["geom"].contains(
        Point(float(p["lon"]), float(p["lat"]))))
    retail_counts.append(c / o["area_km2"] if o["area_km2"] else 0)
retail_vals = retail_counts

inter_n = minmax(inter_vals)
foot_n = minmax(foot_vals)
mix_n = minmax(mix_vals)
retail_n = minmax(retail_vals)

# isochrone from each mahalle centroid
mahalle_centroid_node = {}
for o in official:
    rp = o["geom"].representative_point()
    x, y = rp.x * M_LON, rp.y * M_LAT
    best, best_d = None, 1e18
    for n, (nx_, ny_) in node_coords.items():
        d = (nx_ - x) ** 2 + (ny_ - y) ** 2
        if d < best_d:
            best, best_d = n, d
    mahalle_centroid_node[o["name"]] = best

rows = []
for idx, o in enumerate(sorted(official, key=lambda x: -x["population"])):
    name = o["name"]
    src = mahalle_centroid_node[name]
    # dijkstra cutoff
    dist = nx.single_source_dijkstra_path_length(G, src, cutoff=CUTOFF_M, weight="weight")
    reachable_nodes = set(dist.keys())
    reachable_pop = sum(pop_per_node.get(n, 0) for n in reachable_nodes)
    # mahalles whose centroid node reachable
    reach_mahalle = sum(1 for om in official
                        if mahalle_centroid_node[om["name"]] in reachable_nodes)
    inter_i = inter_vals[[oo["name"] for oo in official].index(name)]
    # walk score: simple weighted average
    i_n = inter_n[[oo["name"] for oo in official].index(name)]
    f_n = foot_n[[oo["name"] for oo in official].index(name)]
    m_n = mix_n[[oo["name"] for oo in official].index(name)]
    r_n = retail_n[[oo["name"] for oo in official].index(name)]
    walk_score = round(0.3 * i_n + 0.25 * m_n + 0.25 * r_n + 0.2 * f_n, 1)
    rows.append({
        "mahalle": name,
        "area_km2": round(o["area_km2"], 3),
        "population": o["population"],
        "intersections_per_km2": round(inter_i, 1),
        "landuse_mix_index": round(mix_vals[[oo["name"] for oo in official].index(name)], 3),
        "retail_pois_per_km2": round(retail_vals[[oo["name"] for oo in official].index(name)], 1),
        "footway_share_pct": round(foot_vals[[oo["name"] for oo in official].index(name)], 1),
        "walk_score": walk_score,
        "reachable_nodes_15min": len(reachable_nodes),
        "reachable_population_15min": int(round(reachable_pop)),
        "reachable_pct_of_district_pop": round(reachable_pop / total_pop * 100, 1),
        "reachable_mahalle_centroids_15min": reach_mahalle,
        "isochrone_cutoff_m": CUTOFF_M,
    })

with open(os.path.join(OUT, "region14_walkability.csv"), "w", newline="",
          encoding="utf-8-sig") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
    w.writeheader()
    w.writerows(rows)

summary = {
    "graph_nodes": G.number_of_nodes(),
    "graph_edges": G.number_of_edges(),
    "cutoff_m": CUTOFF_M,
    "avg_walk_score": round(sum(r["walk_score"] for r in rows) / len(rows), 1),
    "best_walkability": sorted(rows, key=lambda r: -r["walk_score"])[:5],
    "largest_isochrone": sorted(rows, key=lambda r: -r["reachable_population_15min"])[:5],
    "note": ("Isochrone uses the largest connected pedestrian component and a "
             "1.33 m/s walking speed (15 minutes). The walk score is a native "
             "composite of intersection density, land-use mix, retail density "
             "and footway share, each min-max normalised across the 21 mahalles."),
}
json.dump(summary, open(os.path.join(OUT, "walkability14.json"), "w"),
          ensure_ascii=False, indent=1)
print(json.dumps({k: v for k, v in summary.items()
                  if k not in ("best_walkability", "largest_isochrone")},
                 ensure_ascii=False, indent=1))
for r in rows[:6]:
    print(r["mahalle"], r["walk_score"], r["reachable_pct_of_district_pop"])
