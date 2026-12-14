# Provenance and confidence ledger

Grades: **measured** = counted from an official/census source; **proxy** = OSM or model approximation; **estimated** = min-max composite; **needed** = source not yet obtained.

## Counts by grade

| grade | indicators |
|---|---:|
| measured | 2 |
| proxy | 23 |
| estimated | 4 |
| needed | 40 |

## Counts by domain

| domain | measured | proxy | estimated | needed |
|---|---:|---:|---:|---:|
| Area | 1 | 0 | 0 | 0 |
| Cultural participation | 0 | 0 | 0 | 9 |
| Cultural supply | 0 | 5 | 0 | 4 |
| Digital | 0 | 0 | 0 | 1 |
| Economic security | 0 | 0 | 0 | 4 |
| Education | 0 | 1 | 0 | 5 |
| Employment | 0 | 0 | 0 | 2 |
| Environment | 0 | 3 | 0 | 1 |
| Equity | 0 | 0 | 1 | 0 |
| Health | 0 | 1 | 0 | 4 |
| Housing | 0 | 3 | 0 | 4 |
| Income | 0 | 0 | 0 | 2 |
| Investment | 0 | 0 | 1 | 0 |
| Livability | 0 | 0 | 1 | 0 |
| Mobility | 0 | 2 | 0 | 0 |
| Population | 1 | 0 | 0 | 0 |
| Services | 0 | 4 | 0 | 0 |
| Services and environment | 0 | 3 | 0 | 0 |
| Social capital and safety | 0 | 1 | 0 | 3 |
| Social protection | 0 | 0 | 0 | 1 |
| Vulnerability | 0 | 0 | 1 | 0 |

## Indicators

| domain | indicator | grade | source | year | file | column |
|---|---|---|---|---|---|---|
| Economic security | Income per capita | needed | Iran Statistical Center: Household Income and Expenditure Survey | needed |  |  |
| Economic security | Poverty rate | needed | Iran Statistical Center: Household Income and Expenditure Survey | needed |  |  |
| Economic security | Unemployment rate | needed | Iran Statistical Center: Labor Force Survey / Census | needed |  |  |
| Economic security | Informal employment | needed | Labor Force Survey / Social Security Organization | needed |  |  |
| Education | Literacy rate | needed | Census 1395, block level | 1395 |  |  |
| Education | Diploma or higher | needed | Census 1395, block level | 1395 |  |  |
| Education | Mean years of schooling | needed | Census 1395, block level | 1395 |  |  |
| Education | School access | proxy | This project: region14_services.csv | 2025 (OSM) | region14_services.csv | school_beyond_pct |
| Health | Health insurance | needed | Ministry of Health / Iran Health Insurance Organization | needed |  |  |
| Health | Disability | needed | Census 1395 / Ministry of Health | 1395 |  |  |
| Health | Health service access | proxy | This project: region14_services.csv | 2025 (OSM) | region14_services.csv | health_beyond_pct |
| Housing | Floor area per person | proxy | This project: region14_building_stock.csv | 2025 (OSM) | region14_building_stock.csv | floor_m2_per_person |
| Housing | Overcrowding | needed | Census 1395, block level | 1395 |  |  |
| Housing | Small units | proxy | This project: region14_building_stock.csv | 2025 (OSM) | region14_building_stock.csv | buildings_under_50m2_pct |
| Housing | Tenure security | needed | Census 1395, block level | 1395 |  |  |
| Social capital and safety | Age dependency | proxy | This project: region14_social.csv | 2025 (OSM) | region14_social.csv | dependency_ratio_total |
| Social capital and safety | Social trust | needed | Social capital survey | needed |  |  |
| Social capital and safety | Social participation | needed | Social capital survey | needed |  |  |
| Social capital and safety | Crime rate | needed | Police / Judiciary aggregated data | needed |  |  |
| Services and environment | Park access | proxy | This project: region14_services.csv | 2025 (OSM) | region14_services.csv | park_beyond_pct |
| Services and environment | Frequent metro access | proxy | This project: region14_transit_gtfs.csv | 2025 (OSM) | region14_transit_gtfs.csv | pct_people_within_800m_frequent |
| Services and environment | Green space per person | proxy | This project: region14_green.csv | 2025 (OSM) | region14_green.csv | green_m2_per_person |
| Cultural supply | Cultural venues | proxy | This project: region14_quality.csv | 2025 (OSM) | region14_quality.csv | culture_per_10000 |
| Cultural supply | Public libraries | needed | Public Libraries Institution of Iran | needed |  |  |
| Cultural supply | Cinemas and theatres | needed | Ministry of Culture and Islamic Guidance | needed |  |  |
| Cultural supply | Religious sites | proxy | This project: region14_quality.csv | 2025 (OSM) | region14_quality.csv | religious_sites |
| Cultural supply | Sports facilities | proxy | This project: region14_quality.csv | 2025 (OSM) | region14_quality.csv | sports_per_1000 |
| Cultural supply | Cultural land share | needed | Tehran detailed plan / municipality GIS | needed |  |  |
| Cultural supply | Cultural access within 15 minutes | needed | Municipality GIS + walking network | needed |  |  |
| Cultural supply | Land-use mix | proxy | This project: region14_landuse_mix.csv | 2025 (OSM) | region14_landuse_mix.csv | landuse_mix_index |
| Cultural supply | Business diversity | proxy | This project: region14_quality.csv | 2025 (OSM) | region14_quality.csv | business_diversity_1_minus_hhi |
| Cultural participation | Cultural participation | needed | Cultural participation survey | needed |  |  |
| Cultural participation | Book reading | needed | Time-use survey / cultural survey | needed |  |  |
| Cultural participation | Cultural expenditure | needed | Household Income and Expenditure Survey | needed |  |  |
| Cultural participation | Digital access | needed | Census / ICT survey | needed |  |  |
| Cultural participation | Religious participation | needed | Values and attitudes survey | needed |  |  |
| Cultural participation | Library membership | needed | Public Libraries Institution of Iran | needed |  |  |
| Cultural participation | Cinema attendance | needed | Cultural participation survey | needed |  |  |
| Cultural participation | Museum and heritage visits | needed | Cultural participation survey | needed |  |  |
| Cultural participation | Diploma or higher | needed | Census 1395, block level | 1395 |  |  |
| Income | Poverty rate | needed | Household Income and Expenditure Survey | needed |  |  |
| Income | Income gap | needed | Household Income and Expenditure Survey | needed |  |  |
| Employment | Unemployment | needed | Labor Force Survey / Census | needed |  |  |
| Employment | Informal employment | needed | Labor Force Survey / Social Security Organization | needed |  |  |
| Education | No diploma | needed | Census 1395, block level | 1395 |  |  |
| Education | Out of school | needed | Ministry of Education / Census | needed |  |  |
| Health | No health insurance | needed | Ministry of Health / Iran Health Insurance Organization | needed |  |  |
| Health | Disability | needed | Census 1395 / Ministry of Health | 1395 |  |  |
| Housing | Overcrowding | needed | Census 1395, block level | 1395 |  |  |
| Housing | Lack of basic facilities | needed | Census 1395, block level | 1395 |  |  |
| Housing | Small units | proxy | This project: region14_building_stock.csv | 2025 (OSM) | region14_building_stock.csv | buildings_under_50m2_pct |
| Services | School beyond 15 minutes | proxy | This project: region14_services.csv | 2025 (OSM) | region14_services.csv | school_beyond_pct |
| Services | Health center beyond 15 minutes | proxy | This project: region14_services.csv | 2025 (OSM) | region14_services.csv | health_beyond_pct |
| Services | Park beyond 15 minutes | proxy | This project: region14_services.csv | 2025 (OSM) | region14_services.csv | park_beyond_pct |
| Services | Daily shop beyond 15 minutes | proxy | This project: region14_services.csv | 2025 (OSM) | region14_services.csv | daily_beyond_pct |
| Environment | Flood risk | proxy | This project: region14_hazard.csv | 2025 (OSM) | region14_hazard.csv | flood_risk_proxy |
| Environment | Heat risk | proxy | This project: region14_environment.csv | 2025 (OSM) | region14_environment.csv | heat_risk_proxy |
| Environment | Noise | proxy | This project: region14_environment.csv | 2025 (OSM) | region14_environment.csv | noise_proxy_0_100 |
| Environment | Air quality | needed | Tehran Air Quality Control Company | needed |  |  |
| Mobility | Frequent transit access | proxy | This project: region14_transit_gtfs.csv | 2025 (OSM) | region14_transit_gtfs.csv | pct_people_within_800m_frequent |
| Mobility | Walk score | proxy | This project: region14_walkability.csv | 2025 (OSM) | region14_walkability.csv | walk_score |
| Digital | No home internet | needed | Census / ICT survey | needed |  |  |
| Social protection | Welfare coverage gap | needed | Imam Khomeini Relief Foundation / State Welfare Organization | needed |  |  |
| Population | Population | measured | Official mahalle population table (data.tehran.ir) | ~1395 | region14_access_official.csv | population |
| Area | Mahalle area | measured | Official mahalle boundary | ~1395 | region14_access_official.csv | area_km2 |
| Livability | J1 livability index | estimated | This project: 34_livability14.py | 2025 | region14_livability.csv | livability_index |
| Equity | J2 spatial equity deviation | estimated | This project: 34_livability14.py | 2025 | region14_livability.csv | equity_deviation |
| Investment | J3 investment priority | estimated | This project: 34_livability14.py | 2025 | region14_livability.csv | investment_priority |
| Vulnerability | J4 vulnerability index | estimated | This project: 34_livability14.py | 2025 | region14_livability.csv | vulnerability_index |
