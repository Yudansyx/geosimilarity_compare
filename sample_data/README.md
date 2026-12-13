# Sample data

`geolaws_demo.geojson` contains 36 synthetic observation points in EPSG:3857.
It is deterministic teaching data, not a real environmental survey.

Fields:

- `station`: station label;
- `elev_m`: synthetic elevation in metres;
- `rain_mm`: synthetic annual precipitation in millimetres;
- `green_ndvi`: synthetic vegetation index;
- `soil_om`: synthetic soil organic matter value;
- `habitat`: synthetic continuous habitat observation used as the prediction target;
- `landuse`: synthetic land-use label for display.

Suggested demonstrations:

1. **Similarity Search:** use the same file as candidate and reference layers;
   select one to three reference points in the reference layer and choose
   `elev_m`, `rain_mm`, `green_ndvi`, `soil_om` as environmental fields.
2. **Prediction Comparison:** target `habitat`, the same four environmental
   fields, k = 5, heterogeneity k = 5.
3. **Heterogeneity Scan:** target `habitat`, k = 5.

The data are deliberately free of missing values and constant fields so that a
first demonstration does not require any preparation.
