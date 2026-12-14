# Social trust, belonging, local identity and cultural experience

Indicators for the 21 official mahalles of District 14, Tehran. Direction is the sign in the score: `+` raises the score, `-` lowers it.

`current` means the column exists now. `proxy` means it is an approximation. `needed` means the dataset must be obtained.

## Social trust

| Indicator | Measure | Online source | Current column or needed dataset | Status | Direction | Weight |
|---|---|---|---|---|---:|---:|
| Local associations | Community centres, NGOs, charities and clubs per 10,000 residents | OpenStreetMap Overpass API (amenity=community_centre, office=ngo, club=*) | `associations_per_10000` | current | + | 0.20 |
| Third places | Cafes, restaurants, parks, playgrounds and libraries per 10,000 residents | OpenStreetMap Overpass API (amenity=cafe, leisure=park) | `third_places_per_10000` | current | + | 0.15 |
| Access to third places | Share of residents within 400 m of a third place | This project: 100 m population grid + OSM | `pct_people_within_400m_third_place` | current | + | 0.15 |
| Street activity | Retail and food businesses per square kilometre, a natural-surveillance proxy | OpenStreetMap (shop=*, amenity=cafe/restaurant) from data14/tiles | `shops_per_km2` | proxy | + | 0.10 |
| Crime | Reported crimes per 10,000 residents | Tehran Police / Tehran 137 open data | Needed: Mahalle-level crime counts | needed | - | 0.15 |
| Generalised trust | Share of residents who say most people can be trusted | Social capital survey (mahalle sample) | Needed: Mahalle-level trust score | needed | + | 0.25 |

**Weight total: 1.00**

## Sense of belonging

| Indicator | Measure | Online source | Current column or needed dataset | Status | Direction | Weight |
|---|---|---|---|---|---:|---:|
| Length of residence | Share of residents who have lived in the mahalle for 5 years or more | Census 1395 block table: total migrants per block (proxy: non-migrant share) | `non_migrant_share` | proxy | + | 0.25 |
| Home ownership | Share of households that own their dwelling | Census 1395 block table: tenure columns (ملکی/رهن/استیجاری/سایر/اظهارنشده) | `pct_owner_occupied` | current | + | 0.15 |
| Everyday access | Share of residents within 400 m of a bakery, daily shop, school or park | This project: 100 m population grid + OpenStreetMap extract | `pct_people_within_400m_daily` | current | + | 0.20 |
| Local gathering places | Mosques, community centres, parks and markets per 10,000 residents | OpenStreetMap Overpass API (amenity=place_of_worship, leisure=park) | `gathering_per_10000` | current | + | 0.15 |
| Felt belonging | Share of residents who agree that they feel part of the mahalle | Mahalle survey: 40_belonging_survey14.py (Likert 1-5, >=30 per mahalle) | `felt_belonging_score` | proxy | + | 0.25 |

**Weight total: 1.00**

## Local identity

| Indicator | Measure | Online source | Current column or needed dataset | Status | Direction | Weight |
|---|---|---|---|---|---:|---:|
| Heritage | Historic buildings, sites and heritage records per square kilometre | OpenStreetMap Overpass API (historic=*, heritage=*) + Wikidata | `heritage_per_km2` | current | + | 0.25 |
| Named landmarks | Named attractions, museums and historic places per square kilometre | OpenStreetMap Overpass API + Wikidata geosearch | `landmarks_per_km2` | current | + | 0.15 |
| Local culture places | Markets, bookshops, craft and music shops per 10,000 residents | OpenStreetMap Overpass API (amenity=marketplace, shop=books, craft=*) | `local_culture_per_10000` | current | + | 0.15 |
| Public art | Murals, statues and memorials per square kilometre | OpenStreetMap Overpass API (tourism=artwork, historic=memorial) | `public_art_per_km2` | current | + | 0.15 |
| Local events | Local ceremonies and festivals per year | Tehran Cultural Centres (farhangsara.ir) + municipality calendar | Needed: Event counts by mahalle | needed | + | 0.10 |
| Identity participation | Share of residents who take part in local ceremonies or groups | Mahalle survey | Needed: Mahalle-level participation | needed | + | 0.20 |

**Weight total: 1.00**

## Cultural experience quality

| Indicator | Measure | Online source | Current column or needed dataset | Status | Direction | Weight |
|---|---|---|---|---|---:|---:|
| Cultural venues | Theatres, cinemas, museums, galleries, libraries and cultural centres per 10,000 residents | OpenStreetMap Overpass API + Ministry of Culture venue list | `culture_per_10000` | current | + | 0.20 |
| Venue diversity | Shannon diversity of cultural venue types | OpenStreetMap Overpass API | `culture_type_diversity` | current | + | 0.15 |
| Cultural access | Share of residents within 800 m of a cultural venue | This project: 100 m population grid + OSM | `pct_people_within_800m_culture` | current | + | 0.20 |
| Venue rating | Mean Google rating of cultural venues, weighted by review count | Google Places API (New): rating, userRatingCount | Needed: API key and venue match table | needed | + | 0.15 |
| Programme | Cultural events per month at venues in the mahalle | Tehran Cultural Centres (farhangsara.ir) + venue websites | Needed: Event counts by mahalle | needed | + | 0.15 |
| Affordability | Share of cultural venues that are free or low cost | Google Places API priceLevel + venue price lists | Needed: Price level by venue | needed | + | 0.15 |

**Weight total: 1.00**

## Online sources and extraction method

| Source | Link | What to extract | Method |
|---|---|---|---|
| OpenStreetMap | https://overpass-turbo.eu | Amenity, leisure, historic, tourism, shop and craft tags | Query the district bbox with Overpass, then point-in-polygon join to the 21 mahalle polygons |
| Wikidata | https://query.wikidata.org | Monuments, museums and heritage items with coordinates | SPARQL geosearch around the district, then join to mahalles |
| Google Places API (New) | https://developers.google.com/maps/documentation/places/web-service/overview | rating, userRatingCount, priceLevel, opening hours | Use 20_google_places14.py with a key; match venues by name and location |
| Iran Statistical Center | https://amar.org.ir | Duration of residence, tenure, household size, education | Census block tables, aggregated to mahalle boundaries |
| Tehran 137 | https://137.tehran.ir | Complaints about noise, disorder, lighting, services | Request aggregated counts by mahalle and month |
| Tehran open data | https://data.tehran.ir | Parks, cultural centres, municipal facilities | Download layers and join to mahalles |
| Municipality GIS | https://gis.tehran.ir | Heritage register, cultural land use, detailed plan | Download polygons and intersect with mahalles |
| Tehran Cultural Centres | https://farhangsara.ir | Event calendar by cultural centre | Count events per centre per month, then assign the centre to its mahalle |
| Public Libraries Institution | https://iranpl.ir | Library locations, membership and loans | Join library addresses to mahalles |

Access shares use the 100 m population grid (`region14_population_cells.geojson`) and straight-line radii. Rates per 10,000 use the official mahalle population. Survey indicators need a mahalle sample; no open dataset gives them at this scale.
