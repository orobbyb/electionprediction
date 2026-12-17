# Kansas Policy Atlas

Independent public research by Otto Brown. Policy evidence reviewed December 17, 2026.

Python prepares Census geography and county context before publication. The browser displays those saved GeoJSON and JSON layers and can retry live Census services manually. This avoids requiring each visitor to download directly from several external APIs.

## Included data

- Official Census TIGERweb counties, incorporated places, State House and State Senate polygons, filtered to Kansas (state FIPS 20).
- 2020–2024 ACS five-year population and median household income, with 90% margins of error.
- 2020–2024 ACS five-year bachelor’s degree attainment (age 25+), household broadband subscription, and people below poverty level; percentages derived from detailed-table counts with approximate 90% margins of error.
- Selected inventory of 11 local/utility actions and 10 facilities/proposals, with 78 source references. This is not a complete statewide census.

## Reproduce

From the repository root:

```bash
python3 scripts/build_kansas.py --output public/kansas --require-complete
python3 -m unittest discover -s tests -p 'test_kansas*.py'
npm run build:pages
```

The Python pipeline uses the standard library. Census query API requests now require a key; this pipeline instead reads the documented public table-based summary files, streaming only the Kansas county rows. No API key is needed for this bulk-download route. Output includes `Kansas_GIS_Snapshot.json`, `county-summary.csv`, `Kansas_Overview.svg`, `reviewed-records.json`, and `build-report.json`. The strict mode prevents publishing a missing or failed boundary/Census refresh. Without strict mode, it retains previous successful data with original retrieval dates and explicit error metadata.

## Interpretation

Policy review dates and geographic retrieval dates are independent. A new build does not make local legal status current. Check signed instruments, publication, jurisdiction, exceptions, sunsets and litigation before relying on a restriction. A county pin does not extend county zoning into incorporated cities. Utility service pauses are distinct from construction bans.

All pins are generalized community reference points, not verified parcels. The county join uses the county name in the source register; the pipeline intentionally does not assign legislative districts from those coordinates. Do not use these points for setbacks, parcel ownership, environmental exposure calculations or site suitability.

Percentages are calculated from detailed tables B15003, B28002 and B17001. Numerator-sum MOEs use the square root of summed squared MOEs; percentage MOEs use the ACS subset formula with the conservative ratio fallback when needed. These are approximations and may differ from published rounded Data Profiles. See https://www2.census.gov/programs-surveys/acs/tech_docs/statistical_testing/2025_Instructions_for_Stat_Testing_ACS.pdf and https://www.census.gov/programs-surveys/acs/data/summary-file.html.

Census percentages are context measures, not forecasts of AI displacement. Broadband subscription is different from service coverage, quality or speed. ACS measures describe a five-year period; they are not December 2026 headcounts. Negative Census sentinel values are treated as unavailable. Estimates with large margins of error need cautious interpretation.

The Python-generated SVG is a static companion using the same county geometry and inventory. GIS overlays do not demonstrate causation, legal water entitlement, spare electrical capacity or economic benefit.

## Useful next layers

KGS water-rights and well-level data, aquifer boundaries, groundwater management districts, USDA soils/cropland, utility territories, permitted backup generators and public schools/hospitals would strengthen site-level research. Add each with its source, date, scale and limitations. Parcel-level joins require reviewed public parcel locations first.

## Brand and licenses

The site embeds DM Serif Display and DM Sans, both under the included SIL Open Font Licenses. Colors follow Otto Brown’s forest, midnight, cream and teal palette. Gold is confined to the dark header. Public policy source articles remain owned by their publishers and are linked rather than republished.

No recurring refresh is scheduled. Rebuild manually when you want new geographic data and separately review policy records.
