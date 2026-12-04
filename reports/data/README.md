# `zagreb_districts.geojson`

The boundaries of Zagreb's 17 city districts (gradske četvrti), read by
`reports/districts.py`. One feature per line, ordered by the city's code;
properties `code` (`JMS_MB`) and `name` (`JMS_IME`, the official name).

## Source

- Dataset: "Gradske četvrti - prostorna jedinica mjesne samouprave za
  područje Grada Zagreba", Grad Zagreb, Registar prostornih jedinica:
  https://data.gov.hr/ckan/en/dataset/gradske-cetvrti-prostorna-jedinica-mjesne-samouprave-za-podrucje-grada-zagreba
- File: `rpj_gc.zip` (245 497 bytes, SHA-256 `6d7bb867...3042b5`), downloaded
  on 4 December 2026 from
  https://data.zagreb.hr/dataset/9c52e229-09bf-4569-8e01-37f338070d02/resource/f2406ad9-34bf-4235-aa24-d71a08ae2863/download/rpj_gc.zip
- State of the data: 3 February 2025 (the `datum_a` column, the files'
  dates and the server's `Last-Modified`). The portal's record was last
  changed on 15 April 2026.
- Licence: Otvorena dozvola, https://data.gov.hr/otvorena-dozvola (read on
  4 December 2026): any use, also commercial; copying, distributing and
  adapting are allowed; the source, the date of the last change and a link
  to the dataset must be given and changes must be named. No share-alike.
  The credit is in `THIRD_PARTY_NOTICES.md` and on the privacy page.

## How the file was made

The shapefile is in HTRS96 / Croatia TM (EPSG:3765, from its `.prj`): 17
polygons, 35 766 points, a valid polygon coverage (no gaps, no overlaps).
Simplifying each polygon alone would open gaps between neighbours, so the
whole coverage is simplified at once with PostGIS `ST_CoverageSimplify`,
which keeps shared edges shared. Tolerance 3 (metres): 16 794 points left,
and no boundary moved by more than 4.8 m (Hausdorff distance), far less than
the 150 m grid of public points.

With PostgreSQL 16, PostGIS 3.7 (GEOS 3.12 or newer) and its `shp2pgsql`:

```sh
createdb districts_build
psql -d districts_build -c "CREATE EXTENSION postgis"
shp2pgsql -s 3765 -W UTF-8 RPJ_GC.shp rpj_gc | psql -q -d districts_build
psql -d districts_build -At -f export.sql -o zagreb_districts.geojson
dropdb districts_build
```

`export.sql`:

```sql
SELECT '{"type": "FeatureCollection", "features": [' || E'\n'
    || string_agg(
        json_build_object(
            'type', 'Feature',
            'properties', json_build_object('code', jms_mb, 'name', jms_ime),
            'geometry',
            ST_AsGeoJSON(ST_Transform(ST_SetSRID(simplified, 3765), 4326), 6)::json
        )::text,
        E',\n' ORDER BY jms_mb
    )
    || E'\n]}'
FROM (
    SELECT jms_mb, jms_ime, ST_CoverageSimplify(geom, 3) OVER () AS simplified
    FROM rpj_gc
) AS districts;
```

Coordinates are WGS 84, longitude first, 6 decimals (about 0.1 m).

## Checked after converting

256 490 points on a 50 m grid inside the city's original outline were looked
up with `reports.districts.district_name`: 1 got no district (it lies on the
city's outer edge, 0.0 m from the original boundary) and 4 got the
neighbouring district (none farther than 0.7 m from the original boundary).
No point inside the city fell into a gap.

After replacing the file, run `make test`:
`reports/tests/test_districts.py` checks the 17 names and known places.
