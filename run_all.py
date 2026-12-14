"""Rebuild every derived output in out14/ with one command.

Runs the local scripts in dependency order (no network).  Each step is timed.
The pipeline stops on the first failed step.  41_geography_check14.py is a
gate: if it reports drift (exit code 1) the pipeline stops before the
provenance, stability, typology and export steps.

Usage:
  python3 run_all.py              run the full chain
  python3 run_all.py --list       show the steps and exit
  python3 run_all.py --from 34    start at 34_livability14.py
  python3 run_all.py --skip-export  stop before 12_export14.py
"""
import os
import subprocess
import sys
import time

BASE = os.path.dirname(os.path.abspath(__file__))

# (script, inputs that must exist before the step runs)
STEPS = [
    ("14_deep14.py", []),
    ("15_clean14.py", []),
    ("16_coverage14.py", []),
    ("18_population14.py", []),
    ("19_corridors14.py", []),
    ("20_density14.py", []),
    ("21_walk14.py", []),
    ("22_green14.py", []),
    ("23_buildings14.py", []),
    ("24_population_grid14.py", []),
    ("17_access14.py", ["out14/region14_mahalleh.geojson"]),
    ("25_services14.py", ["out14/region14_population_cells.geojson"]),
    ("26_street_quality14.py", ["out14/region14_pois.csv"]),
    ("27_landuse_mix14.py", []),
    ("28_building_stock14.py", []),
    ("29_transit_detail14.py", []),
    ("30_walkability14.py", ["out14/region14_street_quality.csv"]),
    ("31_environment14.py", []),
    ("32_hazard14.py", []),
    ("33_quality14.py", []),
    ("33_social14.py", []),
    ("35_heat_island14.py", []),
    ("36_transit_gtfs14.py", []),
    ("34_livability14.py", ["out14/region14_walkability.csv"]),
    ("37_indicator_matrix.py", []),
    ("38_culture_trust14.py", []),
    ("41_geography_check14.py", ["out14/region14_mahalleh.geojson"]),
    ("42_provenance14.py", ["out14/indicator_matrix.csv"]),
    ("43_rank_stability14.py", ["out14/region14_livability_components.csv"]),
    ("44_typology14.py", ["out14/region14_services.csv"]),
    ("12_export14.py", []),
]

GATE = "41_geography_check14.py"


def exists(rel):
    return os.path.exists(os.path.join(BASE, rel))


def main(argv):
    start_at = None
    if "--list" in argv:
        for script, needs in STEPS:
            print("%-32s needs: %s" % (script, ", ".join(needs) or "-"))
        return 0
    if "--from" in argv:
        start_at = argv[argv.index("--from") + 1]
    skip_export = "--skip-export" in argv

    started = time.time()
    ran = 0
    names = [s for s, _ in STEPS]
    if start_at and start_at not in names:
        print("Unknown --from step: %s" % start_at)
        return 2
    start_idx = names.index(start_at) if start_at else 0
    for script, needs in STEPS[start_idx:]:
        if skip_export and script == "12_export14.py":
            print("[skip] 12_export14.py (--skip-export)")
            continue
        missing = [n for n in needs if not exists(n)]
        if missing:
            print("[skip] %s: missing %s" % (script, ", ".join(missing)))
            continue

        print("\n=== %s ===" % script, flush=True)
        t0 = time.time()
        proc = subprocess.run([sys.executable, script], cwd=BASE)
        dt = time.time() - t0
        ran += 1
        if proc.returncode != 0:
            if script == GATE:
                print("\nSTOP: %s reported drift (exit %d).  See out14/geography_check14.json."
                      % (script, proc.returncode), flush=True)
            else:
                print("\nSTOP: %s failed (exit %d) after %.1fs."
                      % (script, proc.returncode, dt), flush=True)
            return proc.returncode
        print("--- %s ok in %.1fs" % (script, dt), flush=True)

    print("\nAll %d steps passed in %.1fs." % (ran, time.time() - started), flush=True)
    print("Check out14/geography_check14.json for the geography gate.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
