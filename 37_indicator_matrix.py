"""Build a concrete indicator matrix for social status, cultural status and deprivation.

Outputs:
  out14/indicator_matrix.csv
  out14/indicator_matrix.md

Direction is the sign in the composite:
  +  higher indicator value increases the construct score
  -  higher indicator value decreases the construct score

For deprivation, a higher score means more deprived.  Thus poverty has "+",
while access to transit has "-".
"""
import csv
import os

BASE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(BASE, "out14")

# construct, domain, indicator, measure, source, current_file, current_column,
# needed_dataset, status, direction, weight
ROWS = [
    # ---------------- SOCIAL STATUS ----------------
    ("Social status", "Economic security", "Income per capita",
     "Mean equivalized household income per person",
     "Iran Statistical Center: Household Income and Expenditure Survey",
     "", "", "Mahalle-level small-area estimate of mean equivalized income",
     "needed", "+", 0.08),
    ("Social status", "Economic security", "Poverty rate",
     "Share of population below 50% of median equivalized income",
     "Iran Statistical Center: Household Income and Expenditure Survey",
     "", "", "Mahalle-level poverty headcount",
     "needed", "-", 0.07),
    ("Social status", "Economic security", "Unemployment rate",
     "Share of labor force 15+ who are unemployed",
     "Iran Statistical Center: Labor Force Survey / Census",
     "", "", "Mahalle-level unemployment rate",
     "needed", "-", 0.05),
    ("Social status", "Economic security", "Informal employment",
     "Share of employed 15+ without social insurance",
     "Labor Force Survey / Social Security Organization",
     "", "", "Mahalle-level informal employment rate",
     "needed", "-", 0.05),
    ("Social status", "Education", "Literacy rate",
     "Share of population 10+ who can read and write",
     "Census 1395, block level",
     "", "", "Mahalle-level literacy rate",
     "needed", "+", 0.06),
    ("Social status", "Education", "Diploma or higher",
     "Share of population 20+ with diploma or higher",
     "Census 1395, block level",
     "", "", "Mahalle-level education attainment",
     "needed", "+", 0.05),
    ("Social status", "Education", "Mean years of schooling",
     "Mean years of schooling, population 25+",
     "Census 1395, block level",
     "", "", "Mahalle-level mean years of schooling",
     "needed", "+", 0.04),
    ("Social status", "Education", "School access",
     "Share of residents more than 15 minutes from a school",
     "This project: region14_services.csv",
     "region14_services.csv", "school_beyond_pct", "",
     "current", "-", 0.05),
    ("Social status", "Health", "Health insurance",
     "Share of population covered by basic health insurance",
     "Ministry of Health / Iran Health Insurance Organization",
     "", "", "Mahalle-level insurance coverage",
     "needed", "+", 0.05),
    ("Social status", "Health", "Disability",
     "Share of population with a disability",
     "Census 1395 / Ministry of Health",
     "", "", "Mahalle-level disability rate",
     "needed", "-", 0.04),
    ("Social status", "Health", "Health service access",
     "Share of residents more than 15 minutes from a health center",
     "This project: region14_services.csv",
     "region14_services.csv", "health_beyond_pct", "",
     "current", "-", 0.06),
    ("Social status", "Housing", "Floor area per person",
     "Residential floor area per person, square metres",
     "This project: region14_building_stock.csv",
     "region14_building_stock.csv", "floor_m2_per_person",
     "Census: housing floor area per person",
     "proxy", "+", 0.05),
    ("Social status", "Housing", "Overcrowding",
     "Share of households with more than 2.5 persons per room",
     "Census 1395, block level",
     "", "", "Mahalle-level overcrowding rate",
     "needed", "-", 0.04),
    ("Social status", "Housing", "Small units",
     "Share of residential buildings with footprint under 50 square metres",
     "This project: region14_building_stock.csv",
     "region14_building_stock.csv", "buildings_under_50m2_pct",
     "Census: share of dwelling units under 50 square metres",
     "proxy", "-", 0.03),
    ("Social status", "Housing", "Tenure security",
     "Share of households with owner-occupied or secure tenure",
     "Census 1395, block level",
     "", "", "Mahalle-level tenure security",
     "needed", "+", 0.03),
    ("Social status", "Social capital and safety", "Age dependency",
     "Age dependency ratio: (under 15 + 65 plus) / 15-64",
     "This project: region14_social.csv",
     "region14_social.csv", "dependency_ratio_total",
     "Census: age dependency ratio",
     "proxy", "-", 0.04),
    ("Social status", "Social capital and safety", "Social trust",
     "Share of residents who say most people can be trusted",
     "Social capital survey",
     "", "", "Mahalle-level trust score",
     "needed", "+", 0.04),
    ("Social status", "Social capital and safety", "Social participation",
     "Share of residents in at least one local group or volunteer activity",
     "Social capital survey",
     "", "", "Mahalle-level participation rate",
     "needed", "+", 0.03),
    ("Social status", "Social capital and safety", "Crime rate",
     "Reported crimes per 10,000 residents",
     "Police / Judiciary aggregated data",
     "", "", "Mahalle-level crime rate",
     "needed", "-", 0.04),
    ("Social status", "Services and environment", "Park access",
     "Share of residents more than 15 minutes from a park",
     "This project: region14_services.csv",
     "region14_services.csv", "park_beyond_pct", "",
     "current", "-", 0.03),
    ("Social status", "Services and environment", "Frequent metro access",
     "Share of residents within 800 m of a frequent metro station",
     "This project: region14_transit_gtfs.csv",
     "region14_transit_gtfs.csv", "pct_people_within_800m_frequent", "",
     "current", "+", 0.04),
    ("Social status", "Services and environment", "Green space per person",
     "Green space square metres per person",
     "This project: region14_green.csv",
     "region14_green.csv", "green_m2_per_person", "",
     "current", "+", 0.03),

    # ---------------- CULTURAL STATUS ----------------
    ("Cultural status", "Cultural supply", "Cultural venues",
     "Cultural venues per 10,000 residents",
     "This project: region14_quality.csv",
     "region14_quality.csv", "culture_per_10000", "",
     "current", "+", 0.10),
    ("Cultural status", "Cultural supply", "Public libraries",
     "Public libraries per 10,000 residents",
     "Public Libraries Institution of Iran",
     "", "", "Library count by mahalle",
     "needed", "+", 0.08),
    ("Cultural status", "Cultural supply", "Cinemas and theatres",
     "Cinemas and theatres per 10,000 residents",
     "Ministry of Culture and Islamic Guidance",
     "", "", "Venue count by mahalle",
     "needed", "+", 0.06),
    ("Cultural status", "Cultural supply", "Religious sites",
     "Religious sites per 10,000 residents",
     "This project: region14_quality.csv",
     "region14_quality.csv", "religious_sites", "",
     "current", "+", 0.05),
    ("Cultural status", "Cultural supply", "Sports facilities",
     "Sports facilities per 1,000 residents",
     "This project: region14_quality.csv",
     "region14_quality.csv", "sports_per_1000", "",
     "current", "+", 0.05),
    ("Cultural status", "Cultural supply", "Cultural land share",
     "Share of land in cultural, community or religious use",
     "Tehran detailed plan / municipality GIS",
     "", "", "Land-use polygons by mahalle",
     "needed", "+", 0.04),
    ("Cultural status", "Cultural supply", "Cultural access within 15 minutes",
     "Share of residents within 15 minutes of a cultural venue",
     "Municipality GIS + walking network",
     "", "", "Network distance to nearest cultural venue",
     "needed", "+", 0.06),
    ("Cultural status", "Cultural supply", "Land-use mix",
     "Land-use mix index",
     "This project: region14_landuse_mix.csv",
     "region14_landuse_mix.csv", "landuse_mix_index", "",
     "current", "+", 0.03),
    ("Cultural status", "Cultural supply", "Business diversity",
     "Business diversity (1 - Herfindahl-Hirschman index)",
     "This project: region14_quality.csv",
     "region14_quality.csv", "business_diversity_1_minus_hhi", "",
     "current", "+", 0.03),
    ("Cultural status", "Cultural participation", "Cultural participation",
     "Share of residents who attended a cultural event in the last year",
     "Cultural participation survey",
     "", "", "Mahalle-level participation rate",
     "needed", "+", 0.10),
    ("Cultural status", "Cultural participation", "Book reading",
     "Share of residents 15+ who read at least one book in the last year",
     "Time-use survey / cultural survey",
     "", "", "Mahalle-level reading rate",
     "needed", "+", 0.06),
    ("Cultural status", "Cultural participation", "Cultural expenditure",
     "Share of household expenditure on culture and recreation",
     "Household Income and Expenditure Survey",
     "", "", "Mahalle-level small-area estimate",
     "needed", "+", 0.06),
    ("Cultural status", "Cultural participation", "Digital access",
     "Share of households with home internet",
     "Census / ICT survey",
     "", "", "Mahalle-level internet access",
     "needed", "+", 0.05),
    ("Cultural status", "Cultural participation", "Religious participation",
     "Share of residents who attend religious ceremonies regularly",
     "Values and attitudes survey",
     "", "", "Mahalle-level participation rate",
     "needed", "+", 0.05),
    ("Cultural status", "Cultural participation", "Library membership",
     "Library members per 1,000 residents",
     "Public Libraries Institution of Iran",
     "", "", "Membership by mahalle",
     "needed", "+", 0.04),
    ("Cultural status", "Cultural participation", "Cinema attendance",
     "Share of residents who went to cinema in the last year",
     "Cultural participation survey",
     "", "", "Mahalle-level attendance rate",
     "needed", "+", 0.04),
    ("Cultural status", "Cultural participation", "Museum and heritage visits",
     "Share of residents who visited a museum or heritage site in the last year",
     "Cultural participation survey",
     "", "", "Mahalle-level visit rate",
     "needed", "+", 0.05),
    ("Cultural status", "Cultural participation", "Diploma or higher",
     "Share of population 20+ with diploma or higher",
     "Census 1395, block level",
     "", "", "Mahalle-level education attainment",
     "needed", "+", 0.05),

    # ---------------- DEPRIVATION ----------------
    ("Deprivation", "Income", "Poverty rate",
     "Share of population below 50% of median equivalized income",
     "Household Income and Expenditure Survey",
     "", "", "Mahalle-level poverty headcount",
     "needed", "+", 0.08),
    ("Deprivation", "Income", "Income gap",
     "Average shortfall of poor households from the poverty line",
     "Household Income and Expenditure Survey",
     "", "", "Mahalle-level income gap ratio",
     "needed", "+", 0.07),
    ("Deprivation", "Employment", "Unemployment",
     "Share of labor force 15+ who are unemployed",
     "Labor Force Survey / Census",
     "", "", "Mahalle-level unemployment rate",
     "needed", "+", 0.06),
    ("Deprivation", "Employment", "Informal employment",
     "Share of employed 15+ without social insurance",
     "Labor Force Survey / Social Security Organization",
     "", "", "Mahalle-level informal employment rate",
     "needed", "+", 0.06),
    ("Deprivation", "Education", "No diploma",
     "Share of population 20+ without a diploma",
     "Census 1395, block level",
     "", "", "Mahalle-level education attainment",
     "needed", "+", 0.06),
    ("Deprivation", "Education", "Out of school",
     "Share of children 6-17 who are out of school",
     "Ministry of Education / Census",
     "", "", "Mahalle-level out-of-school rate",
     "needed", "+", 0.06),
    ("Deprivation", "Health", "No health insurance",
     "Share of population without basic health insurance",
     "Ministry of Health / Iran Health Insurance Organization",
     "", "", "Mahalle-level insurance gap",
     "needed", "+", 0.05),
    ("Deprivation", "Health", "Disability",
     "Share of population with a disability",
     "Census 1395 / Ministry of Health",
     "", "", "Mahalle-level disability rate",
     "needed", "+", 0.05),
    ("Deprivation", "Housing", "Overcrowding",
     "Share of households with more than 2.5 persons per room",
     "Census 1395, block level",
     "", "", "Mahalle-level overcrowding rate",
     "needed", "+", 0.05),
    ("Deprivation", "Housing", "Lack of basic facilities",
     "Share of households without piped water, toilet or heating",
     "Census 1395, block level",
     "", "", "Mahalle-level facility gap",
     "needed", "+", 0.05),
    ("Deprivation", "Housing", "Small units",
     "Share of residential buildings with footprint under 50 square metres",
     "This project: region14_building_stock.csv",
     "region14_building_stock.csv", "buildings_under_50m2_pct",
     "Census: share of dwelling units under 50 square metres",
     "proxy", "+", 0.05),
    ("Deprivation", "Services", "School beyond 15 minutes",
     "Share of residents more than 15 minutes from a school",
     "This project: region14_services.csv",
     "region14_services.csv", "school_beyond_pct", "",
     "current", "+", 0.03),
    ("Deprivation", "Services", "Health center beyond 15 minutes",
     "Share of residents more than 15 minutes from a health center",
     "This project: region14_services.csv",
     "region14_services.csv", "health_beyond_pct", "",
     "current", "+", 0.03),
    ("Deprivation", "Services", "Park beyond 15 minutes",
     "Share of residents more than 15 minutes from a park",
     "This project: region14_services.csv",
     "region14_services.csv", "park_beyond_pct", "",
     "current", "+", 0.03),
    ("Deprivation", "Services", "Daily shop beyond 15 minutes",
     "Share of residents more than 15 minutes from a daily shop",
     "This project: region14_services.csv",
     "region14_services.csv", "daily_beyond_pct", "",
     "current", "+", 0.03),
    ("Deprivation", "Environment", "Flood risk",
     "Flood risk proxy: low and flat cells",
     "This project: region14_hazard.csv",
     "region14_hazard.csv", "flood_risk_proxy", "",
     "current", "+", 0.03),
    ("Deprivation", "Environment", "Heat risk",
     "Heat risk proxy from land surface temperature and built cover",
     "This project: region14_environment.csv",
     "region14_environment.csv", "heat_risk_proxy", "",
     "current", "+", 0.03),
    ("Deprivation", "Environment", "Noise",
     "Noise proxy from road class and traffic",
     "This project: region14_environment.csv",
     "region14_environment.csv", "noise_proxy_0_100", "",
     "current", "+", 0.02),
    ("Deprivation", "Environment", "Air quality",
     "Annual mean PM2.5 or NO2 at the mahalle",
     "Tehran Air Quality Control Company",
     "", "", "Mahalle-level annual air pollution",
     "needed", "+", 0.02),
    ("Deprivation", "Mobility", "Frequent transit access",
     "Share of residents within 800 m of a frequent metro station",
     "This project: region14_transit_gtfs.csv",
     "region14_transit_gtfs.csv", "pct_people_within_800m_frequent", "",
     "current", "-", 0.03),
    ("Deprivation", "Mobility", "Walk score",
     "Walkability score",
     "This project: region14_walkability.csv",
     "region14_walkability.csv", "walk_score", "",
     "current", "-", 0.03),
    ("Deprivation", "Digital", "No home internet",
     "Share of households without internet at home",
     "Census / ICT survey",
     "", "", "Mahalle-level internet gap",
     "needed", "+", 0.04),
    ("Deprivation", "Social protection", "Welfare coverage gap",
     "Share of poor households not covered by relief or social insurance",
     "Imam Khomeini Relief Foundation / State Welfare Organization",
     "", "", "Mahalle-level coverage gap",
     "needed", "+", 0.04),
]

FIELDS = ["construct", "domain", "indicator", "measure", "source",
          "current_file", "current_column", "needed_dataset", "status",
          "direction", "weight"]


def check_headers():
    headers = {}
    for name in {r[5] for r in ROWS if r[5]}:
        with open(os.path.join(OUT, name), encoding="utf-8-sig") as f:
            headers[name] = next(csv.reader(f))
    for r in ROWS:
        if r[5]:
            if r[6] not in headers[r[5]]:
                raise SystemExit(f"missing column {r[6]} in {r[5]}")


def check_weights():
    for construct in ("Social status", "Cultural status", "Deprivation"):
        total = sum(r[10] for r in ROWS if r[0] == construct)
        if abs(total - 1.0) > 1e-9:
            raise SystemExit(f"{construct} weights sum to {total}")
        names = [r[2] for r in ROWS if r[0] == construct]
        if len(names) != len(set(names)):
            raise SystemExit(f"duplicate indicator in {construct}")


def write_csv():
    path = os.path.join(OUT, "indicator_matrix.csv")
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(FIELDS + ["data_reference"])
        for r in ROWS:
            if r[5]:
                ref = f"{r[5]}: {r[6]}"
                if r[7]:
                    ref += f"; needed: {r[7]}"
            else:
                ref = f"Needed: {r[7]}"
            w.writerow(list(r) + [ref])


def write_md():
    path = os.path.join(OUT, "indicator_matrix.md")
    with open(path, "w", encoding="utf-8") as f:
        f.write("# Indicator matrix for the 21 mahalles of District 14\n\n")
        f.write("Direction is the sign in the composite score. `+` means a higher "
                "value increases the score. `-` means a higher value decreases it. "
                "For deprivation, a higher score means more deprived.\n\n")
        f.write("`current` means the column exists now. `proxy` means it is an "
                "approximation. `needed` means the dataset must be obtained.\n\n")
        for construct in ("Social status", "Cultural status", "Deprivation"):
            f.write(f"## {construct}\n\n")
            f.write("| Domain | Indicator | Data source | Current column or needed dataset | Status | Direction | Weight |\n")
            f.write("|---|---|---|---|---|---:|---:|\n")
            for r in ROWS:
                if r[0] != construct:
                    continue
                if r[5]:
                    ref = f"`{r[5]}`: `{r[6]}`"
                    if r[7]:
                        ref += f"; needed: {r[7]}"
                else:
                    ref = f"Needed: {r[7]}"
                f.write(f"| {r[1]} | {r[2]} | {r[4]} | {ref} | {r[8]} | {r[9]} | {r[10]:.2f} |\n")
            total = sum(r[10] for r in ROWS if r[0] == construct)
            f.write(f"\n**Weight total: {total:.2f}**\n\n")


def main():
    check_headers()
    check_weights()
    write_csv()
    write_md()
    for construct in ("Social status", "Cultural status", "Deprivation"):
        rows = [r for r in ROWS if r[0] == construct]
        counts = {s: sum(1 for r in rows if r[8] == s) for s in ("current", "proxy", "needed")}
        print(construct, len(rows), counts, "weight", round(sum(r[10] for r in rows), 2))


if __name__ == "__main__":
    main()
