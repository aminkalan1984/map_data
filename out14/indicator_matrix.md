# Indicator matrix for the 21 mahalles of District 14

Direction is the sign in the composite score. `+` means a higher value increases the score. `-` means a higher value decreases it. For deprivation, a higher score means more deprived.

`current` means the column exists now. `proxy` means it is an approximation. `needed` means the dataset must be obtained.

## Social status

| Domain | Indicator | Data source | Current column or needed dataset | Status | Direction | Weight |
|---|---|---|---|---|---:|---:|
| Economic security | Income per capita | Iran Statistical Center: Household Income and Expenditure Survey | Needed: Mahalle-level small-area estimate of mean equivalized income | needed | + | 0.08 |
| Economic security | Poverty rate | Iran Statistical Center: Household Income and Expenditure Survey | Needed: Mahalle-level poverty headcount | needed | - | 0.07 |
| Economic security | Unemployment rate | Iran Statistical Center: Labor Force Survey / Census | Needed: Mahalle-level unemployment rate | needed | - | 0.05 |
| Economic security | Informal employment | Labor Force Survey / Social Security Organization | Needed: Mahalle-level informal employment rate | needed | - | 0.05 |
| Education | Literacy rate | Census 1395, block level | Needed: Mahalle-level literacy rate | needed | + | 0.06 |
| Education | Diploma or higher | Census 1395, block level | Needed: Mahalle-level education attainment | needed | + | 0.05 |
| Education | Mean years of schooling | Census 1395, block level | Needed: Mahalle-level mean years of schooling | needed | + | 0.04 |
| Education | School access | This project: region14_services.csv | `region14_services.csv`: `school_beyond_pct` | current | - | 0.05 |
| Health | Health insurance | Ministry of Health / Iran Health Insurance Organization | Needed: Mahalle-level insurance coverage | needed | + | 0.05 |
| Health | Disability | Census 1395 / Ministry of Health | Needed: Mahalle-level disability rate | needed | - | 0.04 |
| Health | Health service access | This project: region14_services.csv | `region14_services.csv`: `health_beyond_pct` | current | - | 0.06 |
| Housing | Floor area per person | This project: region14_building_stock.csv | `region14_building_stock.csv`: `floor_m2_per_person`; needed: Census: housing floor area per person | proxy | + | 0.05 |
| Housing | Overcrowding | Census 1395, block level | Needed: Mahalle-level overcrowding rate | needed | - | 0.04 |
| Housing | Small units | This project: region14_building_stock.csv | `region14_building_stock.csv`: `buildings_under_50m2_pct`; needed: Census: share of dwelling units under 50 square metres | proxy | - | 0.03 |
| Housing | Tenure security | Census 1395, block level | Needed: Mahalle-level tenure security | needed | + | 0.03 |
| Social capital and safety | Age dependency | This project: region14_social.csv | `region14_social.csv`: `dependency_ratio_total`; needed: Census: age dependency ratio | proxy | - | 0.04 |
| Social capital and safety | Social trust | Social capital survey | Needed: Mahalle-level trust score | needed | + | 0.04 |
| Social capital and safety | Social participation | Social capital survey | Needed: Mahalle-level participation rate | needed | + | 0.03 |
| Social capital and safety | Crime rate | Police / Judiciary aggregated data | Needed: Mahalle-level crime rate | needed | - | 0.04 |
| Services and environment | Park access | This project: region14_services.csv | `region14_services.csv`: `park_beyond_pct` | current | - | 0.03 |
| Services and environment | Frequent metro access | This project: region14_transit_gtfs.csv | `region14_transit_gtfs.csv`: `pct_people_within_800m_frequent` | current | + | 0.04 |
| Services and environment | Green space per person | This project: region14_green.csv | `region14_green.csv`: `green_m2_per_person` | current | + | 0.03 |

**Weight total: 1.00**

## Cultural status

| Domain | Indicator | Data source | Current column or needed dataset | Status | Direction | Weight |
|---|---|---|---|---|---:|---:|
| Cultural supply | Cultural venues | This project: region14_quality.csv | `region14_quality.csv`: `culture_per_10000` | current | + | 0.10 |
| Cultural supply | Public libraries | Public Libraries Institution of Iran | Needed: Library count by mahalle | needed | + | 0.08 |
| Cultural supply | Cinemas and theatres | Ministry of Culture and Islamic Guidance | Needed: Venue count by mahalle | needed | + | 0.06 |
| Cultural supply | Religious sites | This project: region14_quality.csv | `region14_quality.csv`: `religious_sites` | current | + | 0.05 |
| Cultural supply | Sports facilities | This project: region14_quality.csv | `region14_quality.csv`: `sports_per_1000` | current | + | 0.05 |
| Cultural supply | Cultural land share | Tehran detailed plan / municipality GIS | Needed: Land-use polygons by mahalle | needed | + | 0.04 |
| Cultural supply | Cultural access within 15 minutes | Municipality GIS + walking network | Needed: Network distance to nearest cultural venue | needed | + | 0.06 |
| Cultural supply | Land-use mix | This project: region14_landuse_mix.csv | `region14_landuse_mix.csv`: `landuse_mix_index` | current | + | 0.03 |
| Cultural supply | Business diversity | This project: region14_quality.csv | `region14_quality.csv`: `business_diversity_1_minus_hhi` | current | + | 0.03 |
| Cultural participation | Cultural participation | Cultural participation survey | Needed: Mahalle-level participation rate | needed | + | 0.10 |
| Cultural participation | Book reading | Time-use survey / cultural survey | Needed: Mahalle-level reading rate | needed | + | 0.06 |
| Cultural participation | Cultural expenditure | Household Income and Expenditure Survey | Needed: Mahalle-level small-area estimate | needed | + | 0.06 |
| Cultural participation | Digital access | Census / ICT survey | Needed: Mahalle-level internet access | needed | + | 0.05 |
| Cultural participation | Religious participation | Values and attitudes survey | Needed: Mahalle-level participation rate | needed | + | 0.05 |
| Cultural participation | Library membership | Public Libraries Institution of Iran | Needed: Membership by mahalle | needed | + | 0.04 |
| Cultural participation | Cinema attendance | Cultural participation survey | Needed: Mahalle-level attendance rate | needed | + | 0.04 |
| Cultural participation | Museum and heritage visits | Cultural participation survey | Needed: Mahalle-level visit rate | needed | + | 0.05 |
| Cultural participation | Diploma or higher | Census 1395, block level | Needed: Mahalle-level education attainment | needed | + | 0.05 |

**Weight total: 1.00**

## Deprivation

| Domain | Indicator | Data source | Current column or needed dataset | Status | Direction | Weight |
|---|---|---|---|---|---:|---:|
| Income | Poverty rate | Household Income and Expenditure Survey | Needed: Mahalle-level poverty headcount | needed | + | 0.08 |
| Income | Income gap | Household Income and Expenditure Survey | Needed: Mahalle-level income gap ratio | needed | + | 0.07 |
| Employment | Unemployment | Labor Force Survey / Census | Needed: Mahalle-level unemployment rate | needed | + | 0.06 |
| Employment | Informal employment | Labor Force Survey / Social Security Organization | Needed: Mahalle-level informal employment rate | needed | + | 0.06 |
| Education | No diploma | Census 1395, block level | Needed: Mahalle-level education attainment | needed | + | 0.06 |
| Education | Out of school | Ministry of Education / Census | Needed: Mahalle-level out-of-school rate | needed | + | 0.06 |
| Health | No health insurance | Ministry of Health / Iran Health Insurance Organization | Needed: Mahalle-level insurance gap | needed | + | 0.05 |
| Health | Disability | Census 1395 / Ministry of Health | Needed: Mahalle-level disability rate | needed | + | 0.05 |
| Housing | Overcrowding | Census 1395, block level | Needed: Mahalle-level overcrowding rate | needed | + | 0.05 |
| Housing | Lack of basic facilities | Census 1395, block level | Needed: Mahalle-level facility gap | needed | + | 0.05 |
| Housing | Small units | This project: region14_building_stock.csv | `region14_building_stock.csv`: `buildings_under_50m2_pct`; needed: Census: share of dwelling units under 50 square metres | proxy | + | 0.05 |
| Services | School beyond 15 minutes | This project: region14_services.csv | `region14_services.csv`: `school_beyond_pct` | current | + | 0.03 |
| Services | Health center beyond 15 minutes | This project: region14_services.csv | `region14_services.csv`: `health_beyond_pct` | current | + | 0.03 |
| Services | Park beyond 15 minutes | This project: region14_services.csv | `region14_services.csv`: `park_beyond_pct` | current | + | 0.03 |
| Services | Daily shop beyond 15 minutes | This project: region14_services.csv | `region14_services.csv`: `daily_beyond_pct` | current | + | 0.03 |
| Environment | Flood risk | This project: region14_hazard.csv | `region14_hazard.csv`: `flood_risk_proxy` | current | + | 0.03 |
| Environment | Heat risk | This project: region14_environment.csv | `region14_environment.csv`: `heat_risk_proxy` | current | + | 0.03 |
| Environment | Noise | This project: region14_environment.csv | `region14_environment.csv`: `noise_proxy_0_100` | current | + | 0.02 |
| Environment | Air quality | Tehran Air Quality Control Company | Needed: Mahalle-level annual air pollution | needed | + | 0.02 |
| Mobility | Frequent transit access | This project: region14_transit_gtfs.csv | `region14_transit_gtfs.csv`: `pct_people_within_800m_frequent` | current | - | 0.03 |
| Mobility | Walk score | This project: region14_walkability.csv | `region14_walkability.csv`: `walk_score` | current | - | 0.03 |
| Digital | No home internet | Census / ICT survey | Needed: Mahalle-level internet gap | needed | + | 0.04 |
| Social protection | Welfare coverage gap | Imam Khomeini Relief Foundation / State Welfare Organization | Needed: Mahalle-level coverage gap | needed | + | 0.04 |

**Weight total: 1.00**

