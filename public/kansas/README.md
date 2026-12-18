# Kansas Policy Atlas

Independent research for Otto Brown. Policy and tag review: December 17, 2026. The inventory contains 11 local/utility actions and 10 project or operating-campus examples. It is not a complete statewide census.

## Map and overlays

The baseline selector offers a plain reference map, OpenStreetMap streets, and Esri World Imagery satellite/aerial imagery. No Google account or API key is required. Imagery varies in date and resolution and is not live. Provider attribution remains visible. Tiles load only for the view requested; no tile scraping or offline prefetch is provided.

Checkboxes independently show counties, incorporated cities, Kansas House and Senate districts, USGS transportation, USGS hydrography, and aquifers from the Kansas Department of Health and Environment. Aquifer extents are regional geologic context, not water rights, available supply or site suitability. The highways service also depicts other transportation features depending on zoom. Additional layers can be added to the overlay registry.

The ten largest incorporated Kansas cities are ranked using July 1, 2025 Census population estimates (Vintage 2025). Their points are Census place internal points. Names remain visible; displaced labels have leader lines. They are not city hall coordinates.

Hover is computed against every checked polygon layer, including polygon holes. A top polygon does not hide county, House or Senate identity. One point can be in overlapping aquifer units.

## County shading and context

County-policy shading fills the county as a geographic indicator of a county-level action. It **does not** extend county zoning into incorporated cities. Only the five reviewed county zoning/pause records are shaded; city votes and WaterOne service policies are not painted across their parent counties. Blank areas mean unreviewed, not unrestricted.

Demographic shading is independent of outline visibility. Every county detail displays 2020–2024 ACS estimates, 90% margins of error and a Kansas benchmark. Population is compared with the mean population of 105 counties. Income is compared with the Kansas household median, not an average of county medians. Education, broadband and poverty percentages use statewide denominators; raw numerator and denominator counts are shown. Percentage gaps use **percentage points**. Differences are descriptive, not significance tests; county and state estimates overlap.

## Tags and source review

The reviewed evidence JSON includes tags and a source-linked review note for every record. Filter by any or all selected tags. Temporary moratoria, application pauses, final-action pauses, ballot prohibitions, proposed votes, zoning standards, development agreements, proposed conditions and utility service pauses are distinct. Tags also cover water, noise, decommissioning, roads, infrastructure funding, agricultural conversion, benefits and litigation.

Community-benefit commitments are distinct from a standalone community benefits agreement. Barber County Development describes a CBA as a future step; no executed standalone CBA was verified. Developer commitments and staff-proposed conditions are not labeled adopted law. Reported ballot leads retain operative-text uncertainty. Some primary PDFs could not be re-extracted; their prior verified facts and current local reporting remain explicitly qualified in the evidence notes. Consult the operative instrument before legal reliance.

New primary sources include Barber County's agreement page, Emporia's digital infrastructure overlay page, the county-filed Bluestem geotechnical exhibit, the Compass site address published by the Greater Topeka Partnership, and developer/operating-facility address pages. Original primary and local reporting links remain in the source register.

## District view

The table contains all 125 House and 40 Senate districts, incoming/continuing member names, separate operating/approved/proposed/agreement-only counts, project references and local actions. Local decisions are **not** evidence of a legislator's personal position.

House names are parsed from the Kansas Secretary of State's certified 2026 general-election totals. Continuing senators are checked against the official Senate roster and 2024 certified winners; certified 2026 special elections override continuing names. Senate District 8's successor remains unverified because Cindy Holscher is governor-elect. New appointments and vacancies must be checked before the January session.

Counts represent selected **campus reference points**, not individual buildings, complete campus footprints, or every facility. They use a high-confidence address/intersection match or a source-published technical site center intersected with Census 2026 polygons. Census/Esri address matches are not surveys. One campus can span districts. Approximate vicinity pins are explicitly excluded and listed below the table. NetApp's innovation/research campus is a comparator, not counted as a commercial operating center. A development agreement alone is not promoted to land-use approval.

Local-action intersections use city polygons for city actions and county-minus-incorporated-city polygons for county zoning actions. Tiny boundary-only contacts are excluded. The Census geography vintage may lag annexations. WaterOne's service area is not inferred from Johnson County and is excluded from polygon-based district intersections.

## Reproduce

```bash
pip install 'pypdf>=5,<7' 'shapely>=2,<3'
python3 scripts/build_kansas.py --output public/kansas --require-complete
python3 scripts/enrich_kansas.py
python3 tests/validate_kansas_context.py
python3 -m unittest discover -s tests -p 'test_kansas*.py'
npm run build:pages
node tests/kansas-browser.cjs
```

The data build reads official Census table-based summary files and retains Kansas state and county rows. The public Census query API is not used and no API key is embedded. Negative sentinel values remain unavailable. Derived percentage MOEs use the ACS subset formula, with a conservative ratio fallback. Numerator-sum MOEs are approximate. See [Census summary files](https://www.census.gov/programs-surveys/acs/data/summary-file.html).

The enrichment build downloads and vendors Leaflet 1.9.4 with its BSD license, gets official city estimates and aquifer polygons, checks the legislative roster and resolves only source-identified site addresses. It outputs `Kansas_Enrichment.json`, `Kansas_Aquifers.geojson` and `Kansas_District_Context.json`. Data checks verify all 165 districts, the boundary between legislative and other election contests, benchmark denominators, project count conservation and exclusion of unassigned locations.

No recurring refresh is scheduled. Geographic retrieval dates and policy/legal review dates remain independent. A rebuild does not reverify local law. The site uses system sans-serif fonts and white backgrounds.


## County distribution graphics and simulator (December 17, 2026)

County panels now show linear min–max bars with selected-county fill, a solid mean marker and dashed median marker. Each distribution weights the 105 counties equally. This differs from the published statewide household income median and statewide population-weighted percentages, which remain below the charts. Bars summarize point estimates, not uncertainty or statistical significance; ACS margins of error remain in the text.

The state border uses a separate official Census Kansas state polygon, avoiding seams and slivers from independently generalized county edges, drawn independently of county toggles with a white halo and dark outline. USGS highway exports are rendered at 512 pixels per 256-pixel map tile, at 96 dpi, reducing the apparent size of server-rendered road shields. District headings are keyboard-operable sort controls; clicking twice reverses direction. Filters and CSV exports retain the chosen sort.

The Policy Simulator reviews all 21 records and 53 existing tags for model scope. Analyst coding lives transparently in `simulator.js`, with criterion-level source IDs and evidence notes. It compares six illustrative 0–2 safeguard scales: water, electrical cost allocation, noise, restoration, community benefits, and transparency/enforcement. These ordinal levels are a drafting aid, not an empirically calibrated interval scale. Development instruments (allow, conditional, pause, prohibition) are categorical and compared separately. A binding PILOT is a fiscal term, not an executed CBA. A developer claim is not promoted to an enacted obligation. General rules, utility actions and individual projects remain distinguishable by scope and record notes.

Cohorts separate existing actions/agreements/site approvals from proposed terms; reported actions and unresolved ballot outcomes are optional. Unknown safeguards are never zero. Similarity = 100 times one minus the weighted mean absolute difference divided by two, among positively weighted known safeguards. A score requires at least two known safeguards and 35% selected-weight coverage. Instrument differences can override the verbal comparison label but never the numeric safeguard score. The user can adjust priorities from 0 to 10 and draft levels from 0 to 2; all-zero weights disable scores. The common profile is the mean, median and known sample count for each criterion. Rounded means minimize squared distance only under this illustrative coding. Weights change similarity scores; they do not change a criterion's descriptive mean.

The model is not a representative regression, legal compatibility engine, support forecast, effectiveness ranking or source of gubernatorial authority. Jurisdiction, thresholds, sunsets, grandfathering, tariff applicability, enforceability and cumulative effects require further analysis. Score coverage varies across records; missing evidence can make similarity look high, so records are not ranked by score. Drafts export to JSON with weights, cohort, scope, review date and method. No user draft is transmitted to a server. Future comparable metrics should include drought triggers, consumption versus withdrawal, agricultural soils, air emissions, permanent jobs versus fiscal costs and enforcement resources.
