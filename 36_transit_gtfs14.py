"""Metro schedule access per official mahalle using GTFS: District 14.

Reads the Tehran Metro GTFS feed, computes weekday departures and headways for
each station, and reports how many residents live within 800 m of a station and
within 800 m of a frequent station (average headway of 10 minutes or less).

Output:
  out14/region14_transit_gtfs.csv   one row per official mahalle
  out14/transit_gtfs14.json         district totals and notes
"""
import csv
import json
import math
import os
from collections import defaultdict

from shapely.geometry import Point, shape
from shapely.ops import nearest_points
from shapely.strtree import STRtree

BASE = os.path.dirname(os.path.abspath(__file__))
D14 = os.path.join(BASE, "data14")
OUT = os.path.join(BASE, "out14")
GTFS = os.path.join(D14, "gtfs")
M_LAT = 111320.0
M_LON = 111320.0 * math.cos(math.radians(35.665))
RADIUS_M = 800
FREQUENT_MIN = 10.0


def haversine(a, b):
    R = 6371008.8
    p1, p2 = math.radians(a[1]), math.radians(b[1])
    dp = p2 - p1
    dl = math.radians(b[0] - a[0])
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * R * math.asin(math.sqrt(h))


def to_minutes(t):
    if not t:
        return None
    parts = t.split(":")
    if len(parts) != 3:
        return None
    try:
        h, m, s = (int(x) for x in parts)
    except ValueError:
        return None
    return h * 60 + m + s / 60.0


def load_gtfs():
    trips = {}
    weekday_services = set()
    with open(os.path.join(GTFS, "calendar.txt"), encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            if r["monday"] == "1" and r["tuesday"] == "1" and r["wednesday"] == "1":
                weekday_services.add(r["service_id"])
    with open(os.path.join(GTFS, "trips.txt"), encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            if r["service_id"] in weekday_services:
                trips[r["trip_id"]] = r
    # departures per stop
    deps = defaultdict(list)
    with open(os.path.join(GTFS, "stop_times.txt"), encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            if r["trip_id"] not in trips:
                continue
            m = to_minutes(r["departure_time"] or r["arrival_time"])
            if m is None:
                continue
            deps[r["stop_id"]].append(m)
    stops = {}
    with open(os.path.join(GTFS, "stops.txt"), encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            stops[r["stop_id"]] = {
                "name": r["stop_name"],
                "lat": float(r["stop_lat"]),
                "lon": float(r["stop_lon"]),
            }
    routes_by_trip = {t["trip_id"]: t["route_id"] for t in trips.values()}
    return trips, deps, stops, routes_by_trip


def main():
    bd = shape(json.load(open(os.path.join(D14, "boundary_14.geojson")))["geometry"])
    official = []
    for f in json.load(open(os.path.join(D14, "official_mahalle14.geojson")))["features"]:
        p = f["properties"]
        g = shape(f["geometry"]).intersection(bd)
        if not g.is_empty:
            official.append({"name": p["name"], "population": p["population"] or 0,
                             "geom": g})
    off_tree = STRtree([o["geom"] for o in official])

    def owner(lon, lat):
        res = off_tree.query(Point(lon, lat), predicate="intersects")
        if len(res):
            return official[int(res[0])]["name"]
        return None

    def distance_to_mahalle_m(geom, lon, lat):
        p = Point(lon, lat)
        if geom.contains(p):
            return 0.0
        q = nearest_points(geom, p)[0]
        return haversine((lon, lat), (q.x, q.y))

    trips, deps, stops, routes_by_trip = load_gtfs()
    print("weekday trips", len(trips), "stops with service", len(deps), flush=True)

    # per stop stats
    stop_stats = {}
    for sid, times in deps.items():
        if sid not in stops:
            continue
        times = sorted(set(round(t, 1) for t in times))
        if len(times) < 2:
            headway = None
        else:
            headway = (times[-1] - times[0]) / (len(times) - 1)
        peak_hour = defaultdict_count = None
        # peak departures per hour
        hour_counts = defaultdict(int)
        for t in times:
            hour_counts[int(t // 60)] += 1
        peak = max(hour_counts.values()) if hour_counts else 0
        stop_stats[sid] = {
            "name": stops[sid]["name"],
            "lat": stops[sid]["lat"],
            "lon": stops[sid]["lon"],
            "trips_per_day": len(times),
            "avg_headway_min": round(headway, 1) if headway is not None else None,
            "min_headway_min": None,
            "peak_trips_per_hour": peak,
            "frequent": headway is not None and headway <= FREQUENT_MIN,
        }
        # min headway
        diffs = [times[i + 1] - times[i] for i in range(len(times) - 1)]
        if diffs:
            stop_stats[sid]["min_headway_min"] = round(min(diffs), 1)

    # stations within 800 m of each mahalle boundary
    near_stops = {o["name"]: [] for o in official}
    for sid, s in stop_stats.items():
        for o in official:
            if distance_to_mahalle_m(o["geom"], s["lon"], s["lat"]) <= RADIUS_M:
                near_stops[o["name"]].append(sid)

    # population grid
    cells = json.load(open(os.path.join(OUT, "region14_population_cells.geojson")))["features"]
    cell_points = []
    for c in cells:
        g = shape(c["geometry"])
        pt = g.representative_point()
        cell_points.append((pt.x, pt.y, c["properties"]["pop"],
                           c["properties"].get("mahalle", "")))

    # distance from a point to nearest stop (any / frequent)
    def nearest_stop(lat, lon, frequent_only=False):
        best = None
        for sid, s in stop_stats.items():
            if frequent_only and not s["frequent"]:
                continue
            d = haversine((s["lon"], s["lat"]), (lon, lat))
            if best is None or d < best:
                best = d
        return best

    # people within radius per mahalle
    people_any = defaultdict(float)
    people_freq = defaultdict(float)
    for (cx, cy, pop, mah) in cell_points:
        if not mah:
            # assign by point-in-polygon via owner
            mah = owner(cx, cy)
        if mah is None:
            continue
        d_any = nearest_stop(cy, cx, False)
        d_freq = nearest_stop(cy, cx, True)
        if d_any is not None and d_any <= RADIUS_M:
            people_any[mah] += pop
        if d_freq is not None and d_freq <= RADIUS_M:
            people_freq[mah] += pop

    rows = []
    for o in sorted(official, key=lambda x: -x["population"]):
        name = o["name"]
        sids = near_stops[name]
        headways = [stop_stats[s]["avg_headway_min"] for s in sids
                    if stop_stats[s]["avg_headway_min"] is not None]
        trips_total = sum(stop_stats[s]["trips_per_day"] for s in sids)
        rows.append({
            "mahalle": name,
            "area_km2": round(o["geom"].area * M_LAT * M_LON / 1e6, 3),
            "population": o["population"],
            "metro_stations_within_800m": len(sids),
            "metro_station_names": "; ".join(stop_stats[s]["name"] for s in sids),
            "daily_trips_weekday": trips_total,
            "avg_headway_min": round(sum(headways) / len(headways), 1) if headways else "",
            "min_headway_min": round(min(h for h in headways), 1) if headways else "",
            "peak_trips_per_hour": max((stop_stats[s]["peak_trips_per_hour"] for s in sids), default=0),
            "frequent_stations_within_800m": sum(1 for s in sids if stop_stats[s]["frequent"]),
            "people_within_800m_metro": round(people_any[name]),
            "people_within_800m_frequent": round(people_freq[name]),
            "pct_people_within_800m_frequent": round(people_freq[name] / o["population"] * 100, 1) if o["population"] else 0,
        })

    rows.sort(key=lambda r: -r["population"])
    with open(os.path.join(OUT, "region14_transit_gtfs.csv"), "w", newline="",
              encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    nearby_ids = {sid for sids in near_stops.values() for sid in sids}
    summary = {
        "source": "Tehran Metro GTFS (nokhbeh100/TehranMetro, 2020)",
        "service_day": "weekday",
        "station_count_scope": ("unique stations within 800 m of any mahalle "
                                 "boundary; station counts in CSV rows can overlap"),
        "metro_stations_total": len(stop_stats),
        "metro_stations_within_800m_of_district": len(nearby_ids),
        "metro_station_mahalle_pairs": sum(len(v) for v in near_stops.values()),
        "frequent_threshold_min": FREQUENT_MIN,
        "frequent_stations_within_800m_of_district": sum(
            1 for sid in nearby_ids if stop_stats[sid]["frequent"]),
        "frequent_station_mahalle_pairs": sum(
            1 for sids in near_stops.values() for sid in sids
            if stop_stats[sid]["frequent"]),
        "people_within_800m_metro": round(sum(people_any.values())),
        "people_within_800m_frequent": round(sum(people_freq.values())),
        "pct_people_within_800m_frequent": round(sum(people_freq.values()) / sum(o["population"] for o in official) * 100, 1),
        "worst_headway": sorted(rows, key=lambda r: -(r["avg_headway_min"] if r["avg_headway_min"] != "" else 0))[:5],
        "least_covered": sorted(rows, key=lambda r: r["pct_people_within_800m_frequent"])[:5],
        "note": ("Headways come from the GTFS weekday schedule, not real-time. "
                 "Station counts include every station within 800 m of the mahalle "
                 "boundary, including stations outside District 14. Access is measured "
                 "as residents within 800 m of a station. Frequent means an average "
                 "headway of 10 minutes or less. The GTFS feed is from 2020 and may not "
                 "reflect current service."),
    }
    json.dump(summary, open(os.path.join(OUT, "transit_gtfs14.json"), "w"),
              ensure_ascii=False, indent=1)
    print(json.dumps({k: v for k, v in summary.items()
                      if k not in ("worst_headway", "least_covered")},
                     ensure_ascii=False, indent=1))
    for r in rows[:6]:
        print(r["mahalle"], r["metro_stations_within_800m"], r["avg_headway_min"],
              r["people_within_800m_frequent"], r["pct_people_within_800m_frequent"])


if __name__ == "__main__":
    main()
