"""Indicators for social trust, sense of belonging, local identity and the
quality of cultural experience in the 21 official mahalles of District 14.

Online sources
  * OpenStreetMap Overpass API: community centres, associations, third places,
    heritage, public art, local shops and street lamps.
  * This project: 100 m population grid and the existing service layers.
  * Google Places API (New): ratings, review counts, price level.  Needs a key.
  * Census 1395/1405 block tables, Tehran 137 complaints, Ministry of Culture
    and Tehran Cultural Centres: migration, tenure, crime and events.  Needed.

Outputs
  out14/region14_culture_trust.csv   one row per official mahalle
  out14/culture_trust14.json         weights, coverage, notes
  out14/culture_trust_indicators.csv indicator matrix
  out14/culture_trust_indicators.md  readable matrix

Scores are min-max scaled 0-100 across the 21 mahalles and use only the
indicators marked current or proxy; the available weights are renormalised.
"""
import csv
import glob
import json
import math
import os
import xml.etree.ElementTree as ET

from shapely.geometry import Point, shape
from shapely.prepared import prep
from shapely.strtree import STRtree

BASE = os.path.dirname(os.path.abspath(__file__))
D14 = os.path.join(BASE, "data14")
OUT = os.path.join(BASE, "out14")
CACHE = os.path.join(D14, "osm_culture14.json")
M_LAT = 111320.0
M_LON = 111320.0 * math.cos(math.radians(35.665))
LAT0, LON0 = 35.66, 51.48

# construct, indicator, measure, source, current column, needed dataset,
# status, direction, weight
ROWS = [
    # ---------------- SOCIAL TRUST ----------------
    ("Social trust", "Local associations", "Community centres, NGOs, charities and clubs per 10,000 residents",
     "OpenStreetMap Overpass API (amenity=community_centre, office=ngo, club=*)",
     "associations_per_10000", "", "current", "+", 0.20),
    ("Social trust", "Third places", "Cafes, restaurants, parks, playgrounds and libraries per 10,000 residents",
     "OpenStreetMap Overpass API (amenity=cafe, leisure=park)",
     "third_places_per_10000", "", "current", "+", 0.15),
    ("Social trust", "Access to third places", "Share of residents within 400 m of a third place",
     "This project: 100 m population grid + OSM",
     "pct_people_within_400m_third_place", "", "current", "+", 0.15),
    ("Social trust", "Street activity", "Retail and food businesses per square kilometre, a natural-surveillance proxy",
     "OpenStreetMap (shop=*, amenity=cafe/restaurant) from data14/tiles",
     "shops_per_km2", "Municipal lighting and crime data", "proxy", "+", 0.10),
    ("Social trust", "Crime", "Reported crimes per 10,000 residents",
     "Tehran Police / Tehran 137 open data",
     "", "Mahalle-level crime counts", "needed", "-", 0.15),
    ("Social trust", "Generalised trust", "Share of residents who say most people can be trusted",
     "Social capital survey (mahalle sample)",
     "", "Mahalle-level trust score", "needed", "+", 0.25),

    # ---------------- SENSE OF BELONGING ----------------
    ("Sense of belonging", "Length of residence", "Share of residents who have lived in the mahalle for 5 years or more",
     "Census 1395 block table: total migrants per block (proxy: non-migrant share)",
     "non_migrant_share", "Mahalle-level duration of residence (survey or detailed census)", "proxy", "+", 0.25),
    ("Sense of belonging", "Home ownership", "Share of households that own their dwelling",
     "Census 1395 block table: tenure columns (ملکی/رهن/استیجاری/سایر/اظهارنشده)",
     "pct_owner_occupied", "Mahalle-level tenure", "current", "+", 0.15),
    ("Sense of belonging", "Everyday access", "Share of residents within 400 m of a bakery, daily shop, school or park",
     "This project: 100 m population grid + OpenStreetMap extract",
     "pct_people_within_400m_daily", "", "current", "+", 0.20),
    ("Sense of belonging", "Local gathering places", "Mosques, community centres, parks and markets per 10,000 residents",
     "OpenStreetMap Overpass API (amenity=place_of_worship, leisure=park)",
     "gathering_per_10000", "", "current", "+", 0.15),
    ("Sense of belonging", "Felt belonging", "Share of residents who agree that they feel part of the mahalle",
     "Mahalle survey: 40_belonging_survey14.py (Likert 1-5, >=30 per mahalle)",
     "felt_belonging_score", "Mahalle-level belonging score", "proxy", "+", 0.25),

    # ---------------- LOCAL IDENTITY ----------------
    ("Local identity", "Heritage", "Historic buildings, sites and heritage records per square kilometre",
     "OpenStreetMap Overpass API (historic=*, heritage=*) + Wikidata",
     "heritage_per_km2", "Municipality heritage register (gis.tehran.ir)", "current", "+", 0.25),
    ("Local identity", "Named landmarks", "Named attractions, museums and historic places per square kilometre",
     "OpenStreetMap Overpass API + Wikidata geosearch",
     "landmarks_per_km2", "", "current", "+", 0.15),
    ("Local identity", "Local culture places", "Markets, bookshops, craft and music shops per 10,000 residents",
     "OpenStreetMap Overpass API (amenity=marketplace, shop=books, craft=*)",
     "local_culture_per_10000", "", "current", "+", 0.15),
    ("Local identity", "Public art", "Murals, statues and memorials per square kilometre",
     "OpenStreetMap Overpass API (tourism=artwork, historic=memorial)",
     "public_art_per_km2", "", "current", "+", 0.15),
    ("Local identity", "Local events", "Local ceremonies and festivals per year",
     "Tehran Cultural Centres (farhangsara.ir) + municipality calendar",
     "", "Event counts by mahalle", "needed", "+", 0.10),
    ("Local identity", "Identity participation", "Share of residents who take part in local ceremonies or groups",
     "Mahalle survey",
     "", "Mahalle-level participation", "needed", "+", 0.20),

    # ---------------- CULTURAL EXPERIENCE QUALITY ----------------
    ("Cultural experience quality", "Cultural venues", "Theatres, cinemas, museums, galleries, libraries and cultural centres per 10,000 residents",
     "OpenStreetMap Overpass API + Ministry of Culture venue list",
     "culture_per_10000", "", "current", "+", 0.20),
    ("Cultural experience quality", "Venue diversity", "Shannon diversity of cultural venue types",
     "OpenStreetMap Overpass API",
     "culture_type_diversity", "", "current", "+", 0.15),
    ("Cultural experience quality", "Cultural access", "Share of residents within 800 m of a cultural venue",
     "This project: 100 m population grid + OSM",
     "pct_people_within_800m_culture", "", "current", "+", 0.20),
    ("Cultural experience quality", "Venue rating", "Mean Google rating of cultural venues, weighted by review count",
     "Google Places API (New): rating, userRatingCount",
     "", "API key and venue match table", "needed", "+", 0.15),
    ("Cultural experience quality", "Programme", "Cultural events per month at venues in the mahalle",
     "Tehran Cultural Centres (farhangsara.ir) + venue websites",
     "", "Event counts by mahalle", "needed", "+", 0.15),
    ("Cultural experience quality", "Affordability", "Share of cultural venues that are free or low cost",
     "Google Places API priceLevel + venue price lists",
     "", "Price level by venue", "needed", "+", 0.15),
]

FIELDS = ["construct", "indicator", "measure", "source", "current_column",
          "needed_dataset", "status", "direction", "weight"]
CONSTRUCTS = ["Social trust", "Sense of belonging", "Local identity",
              "Cultural experience quality"]


def load_osm():
    """Parse the local OSM tiles once and cache a flat feature list."""
    if os.path.exists(CACHE):
        return json.load(open(CACHE))
    nodes = {}
    for path in sorted(glob.glob(os.path.join(D14, "tiles", "*.osm"))):
        for _event, el in ET.iterparse(path, events=("end",)):
            if el.tag == "node":
                nodes[el.get("id")] = (float(el.get("lon")), float(el.get("lat")))
                el.clear()
    features, seen = [], set()
    for path in sorted(glob.glob(os.path.join(D14, "tiles", "*.osm"))):
        for _event, el in ET.iterparse(path, events=("end",)):
            if el.tag not in ("node", "way", "relation"):
                continue
            tags = {t.get("k"): t.get("v") for t in el.findall("tag")}
            if not tags:
                el.clear()
                continue
            key = (el.tag, el.get("id"))
            if key in seen:
                el.clear()
                continue
            seen.add(key)
            lat = lon = None
            if el.tag == "node":
                lat, lon = float(el.get("lat")), float(el.get("lon"))
            else:
                refs = [m.get("ref") for m in el.findall("nd")]
                if not refs:
                    refs = [m.get("ref") for m in el.findall("member")
                            if m.get("type") == "node"]
                pts = [nodes[r] for r in refs if r in nodes]
                if pts:
                    lon = sum(p[0] for p in pts) / len(pts)
                    lat = sum(p[1] for p in pts) / len(pts)
            if lat is None or lon is None:
                el.clear()
                continue
            features.append({"type": el.tag, "id": el.get("id"),
                             "lat": lat, "lon": lon, "tags": tags})
            el.clear()
    json.dump({"features": features}, open(CACHE, "w"), ensure_ascii=False)
    print("osm features cached:", len(features), flush=True)
    return {"features": features}


def classify(tags):
    """Return the indicator groups a feature belongs to."""
    groups = set()
    culture = None
    amenity = tags.get("amenity", "")
    tourism = tags.get("tourism", "")
    leisure = tags.get("leisure", "")
    office = tags.get("office", "")
    shop = tags.get("shop", "")
    historic = tags.get("historic", "")
    name = tags.get("name", "")

    is_culture_centre = amenity == "community_centre" and (
        "فرهنگ" in name or "culture" in name.lower())
    if is_culture_centre:
        culture = "cultural_centre"
    for key, value, label in (
            ("amenity", "theatre", "theatre"), ("amenity", "cinema", "cinema"),
            ("amenity", "library", "library"), ("amenity", "arts_centre", "arts_centre"),
            ("amenity", "events_venue", "events_venue"),
            ("amenity", "planetarium", "planetarium"), ("amenity", "studio", "studio"),
            ("tourism", "museum", "museum"), ("tourism", "gallery", "gallery")):
        if tags.get(key) == value:
            culture = culture or label
    if culture:
        groups.add("culture")

    cuisine = tags.get("cuisine", "") + " " + name
    is_tea = any(w in cuisine for w in ("چای", "قهوه", "tea", "traditional"))
    if (amenity in {"cafe", "restaurant", "fast_food", "ice_cream", "food_court"}
            or leisure in {"park", "playground"}
            or amenity in {"library", "marketplace"}):
        groups.add("third_place")
    if is_tea:
        groups.add("third_place")

    if (amenity in {"community_centre", "social_centre", "social_facility", "charity"}
            or office in {"ngo", "association", "charity", "foundation"}
            or tags.get("club")):
        groups.add("association")

    if (amenity in {"place_of_worship", "community_centre", "marketplace", "library"}
            or leisure in {"park", "playground"}):
        groups.add("gathering")

    if (historic and historic != "no") or tags.get("heritage"):
        groups.add("heritage")
    if tourism in {"attraction", "museum", "artwork"} or (historic and name):
        groups.add("landmark")
    if tourism == "artwork" or historic == "memorial" or tags.get("memorial"):
        groups.add("public_art")
    if (amenity == "marketplace" or shop in {"books", "music", "art", "craft",
                                             "antiques", "second_hand", "gift",
                                             "stationery", "musical_instrument"}
            or tags.get("craft")):
        groups.add("local_culture")
    if (tags.get("shop") or amenity in {"cafe", "restaurant", "fast_food",
                                        "ice_cream", "food_court", "bakery",
                                        "supermarket", "greengrocer",
                                        "convenience", "butcher"}):
        groups.add("retail")
    if (amenity in {"bakery", "supermarket", "greengrocer", "convenience",
                    "butcher", "marketplace", "school"}
            or leisure == "park"):
        groups.add("daily")
    return groups, culture


def proj(lon, lat):
    return ((lon - LON0) * M_LON, (lat - LAT0) * M_LAT)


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


def shannon(counts):
    total = sum(counts)
    if not total:
        return 0.0
    h = -sum((c / total) * math.log(c / total) for c in counts if c)
    return h


def main():
    boundaries = json.load(open(os.path.join(D14, "official_mahalle14.geojson")))["features"]
    names = [f["properties"]["name"] for f in boundaries]
    geoms = [shape(f["geometry"]) for f in boundaries]
    prepared = [prep(g) for g in geoms]

    pop = {r["mahalle"]: int(r["population_table"]) for r in csv.DictReader(
        open(os.path.join(OUT, "region14_population_grid.csv"), encoding="utf-8-sig"))}
    cells = json.load(open(os.path.join(OUT, "region14_population_cells.geojson")))["features"]
    print("mahalles", len(names), "cells", len(cells), flush=True)

    counts = {n: {k: 0 for k in ("third_place", "association", "gathering",
                                 "heritage", "landmark", "public_art",
                                 "local_culture", "culture", "retail",
                                 "daily")}
              for n in names}
    culture_types = {n: {} for n in names}

    daily = {n: [] for n in names}
    third_pts = {n: [] for n in names}
    gather_pts = {n: [] for n in names}
    culture_pts = {n: [] for n in names}

    osm = load_osm()
    for el in osm["features"]:
        tags = el["tags"]
        lat, lon = el["lat"], el["lon"]
        groups, culture = classify(tags)
        if not groups:
            continue
        pt = Point(lon, lat)
        for name, pg in zip(names, prepared):
            if pg.contains(pt):
                for g in groups:
                    counts[name][g] += 1
                if culture:
                    culture_types[name][culture] = culture_types[name].get(culture, 0) + 1
                if "third_place" in groups:
                    third_pts[name].append((lon, lat))
                if "gathering" in groups:
                    gather_pts[name].append((lon, lat))
                if culture:
                    culture_pts[name].append((lon, lat))
                if "daily" in groups:
                    daily[name].append((lon, lat))
                break

    # population-grid coverage
    cell_pts = []
    for f in cells:
        g = shape(f["geometry"])
        rp = g.representative_point()
        cell_pts.append((f["properties"]["mahalle"], f["properties"]["pop"],
                         proj(rp.x, rp.y)))

    def coverage(points_by_mahalle, radius):
        rate = {}
        for name in names:
            pts = [proj(*p) for p in points_by_mahalle[name]]
            if not pts:
                rate[name] = 0.0
                continue
            tree = STRtree([Point(p) for p in pts])
            inside = 0
            total = 0
            for cell_name, pop_cell, xy in cell_pts:
                if cell_name != name:
                    continue
                total += pop_cell
                q = Point(xy)
                near = tree.query(q.buffer(radius))
                if any(math.hypot(pts[int(i)][0] - xy[0],
                                  pts[int(i)][1] - xy[1]) <= radius for i in near):
                    inside += pop_cell
            rate[name] = round(inside / total * 100, 1) if total else 0.0
        return rate

    cov_third = coverage(third_pts, 400)
    cov_gather = coverage(gather_pts, 400)
    cov_daily = coverage(daily, 400)
    cov_culture = coverage(culture_pts, 800)

    rows = []
    for name in names:
        area = next(f["properties"].get("area_m2", 0) for f in boundaries
                    if f["properties"]["name"] == name)
        area_km2 = area / 1e6 if area else geoms[names.index(name)].area * M_LAT * M_LON / 1e6
        population = pop.get(name, 0)
        c = counts[name]
        types = culture_types[name]
        row = {
            "mahalle": name,
            "area_km2": round(area_km2, 3),
            "population": population,
            "pop_density_km2": round(population / area_km2) if area_km2 else 0,
            "third_places": c["third_place"],
            "third_places_per_10000": round(c["third_place"] / population * 10000, 1) if population else 0,
            "pct_people_within_400m_third_place": cov_third[name],
            "associations": c["association"],
            "associations_per_10000": round(c["association"] / population * 10000, 1) if population else 0,
            "shops": c["retail"],
            "shops_per_km2": round(c["retail"] / area_km2, 1) if area_km2 else 0,
            "heritage_sites": c["heritage"],
            "heritage_per_km2": round(c["heritage"] / area_km2, 2) if area_km2 else 0,
            "landmarks_named": c["landmark"],
            "landmarks_per_km2": round(c["landmark"] / area_km2, 2) if area_km2 else 0,
            "public_art": c["public_art"],
            "public_art_per_km2": round(c["public_art"] / area_km2, 2) if area_km2 else 0,
            "local_culture_places": c["local_culture"],
            "local_culture_per_10000": round(c["local_culture"] / population * 10000, 2) if population else 0,
            "gathering_places": c["gathering"],
            "gathering_per_10000": round(c["gathering"] / population * 10000, 1) if population else 0,
            "pct_people_within_400m_gathering": cov_gather[name],
            "pct_people_within_400m_daily": cov_daily[name],
            "culture_venues": c["culture"],
            "culture_per_10000": round(c["culture"] / population * 10000, 2) if population else 0,
            "culture_types": len(types),
            "culture_type_diversity": round(max(0.0, shannon(list(types.values()))), 3),
            "pct_people_within_800m_culture": cov_culture[name],
            "pct_owner_occupied": None,
            "non_migrant_share": None,
            "felt_belonging_score": None,
            "felt_participation_pct": None,
        }
        rows.append(row)

    # merge census block aggregates when they exist (from 39_census_belonging14.py)
    census_path = os.path.join(OUT, "region14_census_belonging.csv")
    census_rows = {}
    if os.path.exists(census_path):
        for cr in csv.DictReader(open(census_path, encoding="utf-8-sig")):
            census_rows[cr["mahalle"]] = cr
    belonging_cols = [("pct_people_within_400m_daily", "+", 0.20),
                      ("gathering_per_10000", "+", 0.15)]
    if census_rows:
        for row in rows:
            cr = census_rows.get(row["mahalle"])
            if not cr:
                continue
            for col in ("pct_owner_occupied", "non_migrant_share"):
                val = cr.get(col)
                if val not in (None, ""):
                    try:
                        row[col] = float(val)
                    except (ValueError, TypeError):
                        pass
        belonging_cols = belonging_cols + [("pct_owner_occupied", "+", 0.15),
                                           ("non_migrant_share", "+", 0.25)]
        print("census belonging merged for", len(census_rows), "mahalles", flush=True)

    # merge felt-belonging survey when available
    survey_path = os.path.join(OUT, "region14_belonging_survey.csv")
    survey_rows = {}
    if os.path.exists(survey_path):
        for sr in csv.DictReader(open(survey_path, encoding="utf-8-sig")):
            survey_rows[sr["mahalle"]] = sr
    if survey_rows:
        for row in rows:
            sr = survey_rows.get(row["mahalle"])
            if not sr:
                continue
            for col, src in (("felt_belonging_score", "felt_belonging_score"),
                            ("felt_participation_pct", "felt_participation_pct")):
                val = sr.get(src)
                if val not in (None, ""):
                    try:
                        row[col] = float(val)
                    except (ValueError, TypeError):
                        pass
        belonging_cols = belonging_cols + [("felt_belonging_score", "+", 0.25)]
        print("survey belonging merged for", len(survey_rows), "mahalles", flush=True)

    # partial scores from the available indicators
    score_cols = {
        "Social trust": [("associations_per_10000", "+", 0.20),
                         ("third_places_per_10000", "+", 0.15),
                         ("pct_people_within_400m_third_place", "+", 0.15),
                         ("shops_per_km2", "+", 0.10)],
        "Sense of belonging": belonging_cols,
        "Local identity": [("heritage_per_km2", "+", 0.25),
                           ("landmarks_per_km2", "+", 0.15),
                           ("local_culture_per_10000", "+", 0.15),
                           ("public_art_per_km2", "+", 0.15)],
        "Cultural experience quality": [("culture_per_10000", "+", 0.20),
                                        ("culture_type_diversity", "+", 0.15),
                                        ("pct_people_within_800m_culture", "+", 0.20)],
    }
    slug = {"Social trust": "trust", "Sense of belonging": "belonging",
            "Local identity": "identity",
            "Cultural experience quality": "culture_experience"}
    total_weight = {c: sum(r[8] for r in ROWS if r[0] == c) for c in CONSTRUCTS}
    for construct, cols in score_cols.items():
        scaled = {}
        for col, direction, _w in cols:
            scaled[col] = minmax([r[col] for r in rows], direction)
        covered = sum(w for _c, _d, w in cols)
        for i, row in enumerate(rows):
            s = sum(scaled[col][i] * w for col, _d, w in cols) / covered
            row[f"{slug[construct]}_score_available"] = round(s, 1)
            row[f"{slug[construct]}_weight_covered_pct"] = round(
                covered / total_weight[construct] * 100)

    with open(os.path.join(OUT, "region14_culture_trust.csv"), "w", newline="",
              encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    with open(os.path.join(OUT, "culture_trust_indicators.csv"), "w", newline="",
              encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(FIELDS)
        for r in ROWS:
            w.writerow([r[0], r[1], r[2], r[3], r[4], r[5], r[6], r[7], r[8]])
    with open(os.path.join(OUT, "culture_trust_indicators.md"), "w", encoding="utf-8") as f:
        f.write("# Social trust, belonging, local identity and cultural experience\n\n")
        f.write("Indicators for the 21 official mahalles of District 14, Tehran. "
                "Direction is the sign in the score: `+` raises the score, `-` lowers it.\n\n")
        f.write("`current` means the column exists now. `proxy` means it is an "
                "approximation. `needed` means the dataset must be obtained.\n\n")
        for construct in CONSTRUCTS:
            f.write(f"## {construct}\n\n")
            f.write("| Indicator | Measure | Online source | Current column or needed dataset | Status | Direction | Weight |\n")
            f.write("|---|---|---|---|---|---:|---:|\n")
            for r in ROWS:
                if r[0] != construct:
                    continue
                ref = f"`{r[4]}`" if r[4] else f"Needed: {r[5]}"
                f.write(f"| {r[1]} | {r[2]} | {r[3]} | {ref} | {r[6]} | {r[7]} | {r[8]:.2f} |\n")
            f.write(f"\n**Weight total: {sum(r[8] for r in ROWS if r[0] == construct):.2f}**\n\n")
        f.write("## Online sources and extraction method\n\n")
        f.write("| Source | Link | What to extract | Method |\n")
        f.write("|---|---|---|---|\n")
        f.write("| OpenStreetMap | https://overpass-turbo.eu | Amenity, leisure, historic, tourism, shop and craft tags | Query the district bbox with Overpass, then point-in-polygon join to the 21 mahalle polygons |\n")
        f.write("| Wikidata | https://query.wikidata.org | Monuments, museums and heritage items with coordinates | SPARQL geosearch around the district, then join to mahalles |\n")
        f.write("| Google Places API (New) | https://developers.google.com/maps/documentation/places/web-service/overview | rating, userRatingCount, priceLevel, opening hours | Use 20_google_places14.py with a key; match venues by name and location |\n")
        f.write("| Iran Statistical Center | https://amar.org.ir | Duration of residence, tenure, household size, education | Census block tables, aggregated to mahalle boundaries |\n")
        f.write("| Tehran 137 | https://137.tehran.ir | Complaints about noise, disorder, lighting, services | Request aggregated counts by mahalle and month |\n")
        f.write("| Tehran open data | https://data.tehran.ir | Parks, cultural centres, municipal facilities | Download layers and join to mahalles |\n")
        f.write("| Municipality GIS | https://gis.tehran.ir | Heritage register, cultural land use, detailed plan | Download polygons and intersect with mahalles |\n")
        f.write("| Tehran Cultural Centres | https://farhangsara.ir | Event calendar by cultural centre | Count events per centre per month, then assign the centre to its mahalle |\n")
        f.write("| Public Libraries Institution | https://iranpl.ir | Library locations, membership and loans | Join library addresses to mahalles |\n")
        f.write("\nAccess shares use the 100 m population grid (`region14_population_cells.geojson`) "
                "and straight-line radii. Rates per 10,000 use the official mahalle population. "
                "Survey indicators need a mahalle sample; no open dataset gives them at this scale.\n")

    summary = {
        "source_osm": "OpenStreetMap extract in data14/tiles, parsed and cached in data14/osm_culture14.json",
        "population_grid": "out14/region14_population_cells.geojson",
        "mahalle_count": len(rows),
        "population_total": sum(r["population"] for r in rows),
        "weights": {c: round(total_weight[c], 2) for c in CONSTRUCTS},
        "weight_covered_pct": {c: next(r[f"{slug[c]}_weight_covered_pct"] for r in rows)
                               for c in CONSTRUCTS},
        "top": {c: [{"mahalle": r["mahalle"], "score": r[f"{slug[c]}_score_available"]}
                    for r in sorted(rows, key=lambda x: -x[f"{slug[c]}_score_available"])[:5]]
                for c in CONSTRUCTS},
        "bottom": {c: [{"mahalle": r["mahalle"], "score": r[f"{slug[c]}_score_available"]}
                       for r in sorted(rows, key=lambda x: x[f"{slug[c]}_score_available"])[:5]]
                   for c in CONSTRUCTS},
        "note": ("Scores are partial: they use only OSM-based indicators and the "
                 "100 m population grid, and renormalise the available weights. "
                 "Trust, belonging and identity need survey and census data before "
                 "the scores are valid. OSM coverage in Tehran is incomplete, so "
                 "counts are lower bounds and comparisons are relative."),
    }
    json.dump(summary, open(os.path.join(OUT, "culture_trust14.json"), "w"),
              ensure_ascii=False, indent=1)
    print(json.dumps({k: v for k, v in summary.items() if k not in ("top", "bottom")},
                     ensure_ascii=False, indent=1))
    for c in CONSTRUCTS:
        print(c, "top", summary["top"][c][:2], "bottom", summary["bottom"][c][:2])
    print("rows", len(rows), "cols", len(rows[0]))


if __name__ == "__main__":
    main()
