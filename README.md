# GeoSimilarity Compare

GeoSimilarity Compare is a QGIS Processing plugin that turns the three commonly cited laws of geography into reproducible vector-analysis workflows:

- **First Law — spatial dependence:** predict a target from nearby observations.
- **Second Law — spatial heterogeneity:** map how local variability differs from global variability.
- **Third Law — geographic similarity:** rank environmental similarity and predict from environmentally similar observations.

The plugin goes beyond a basic similarity-ranking tool. Its main algorithm compares spatial-proximity and environmental-similarity predictions using the same leave-one-out protocol, reports which model performs better overall and at each feature, and adds a local heterogeneity diagnostic.

## Requirements

- QGIS 3.22 or later in the QGIS 3 series;
- NumPy, which is included in standard QGIS Python installations;
- no account, network service, external executable or proprietary library.

Spatial-distance tools require a **projected coordinate reference system**. Point and polygon layers are supported for prediction and heterogeneity analysis; polygon centroids are used for distance calculations.

## Installation

1. In QGIS, open **Plugins → Manage and Install Plugins**.
2. Choose **Install from ZIP** and select `geosimilarity_compare.zip`.
3. Enable **GeoSimilarity Compare**.
4. Open **Processing → Toolbox** and search for `GeoSimilarity Compare` or `Geographic Laws`.

For manual installation, copy the `geosimilarity_compare` directory into the current QGIS profile's `python/plugins` directory and restart QGIS.

## Tools

### Geographic Similarity Search

Select a candidate layer, a reference layer and matching numeric environmental fields. The tool ranks candidates against the mean reference profile. Reference features can be selected interactively in QGIS.

All profiles are standardized together. Distance is the root-mean-square standardized difference from the reference profile:

`similarity = 100 × exp(−distance)`

Identical profiles score 100. Scores are relative indicators, not probabilities. Output fields are `sim_score`, `sim_dist`, `sim_rank` and `ref_count`; a numeric suffix is added if these names already exist.

### Spatial vs Environmental Prediction Comparison

Choose a numeric observed target, environmental predictor fields and k. Every feature is predicted from k *other* features:

- spatial neighbours use inverse-distance weights;
- environmental neighbours use `exp(−distance)` weights;
- both models use the same leave-one-out protocol and k;
- the overall winner is determined by RMSE;
- per-feature winners are determined by absolute error.

The output includes observed values, predictions, signed errors, the better model, local statistics and heterogeneity classes. Optional outputs include a detailed CSV and a self-contained HTML report with charts and interpretation notes.

### Local Spatial Heterogeneity Scan

For each feature, the focal observation and its k nearest spatial neighbours define a local neighbourhood.

`heterogeneity index = local standard deviation / global standard deviation`

Classes are Low (<0.5), Moderate (0.5–1.0) and High (≥1.0). The index describes local attribute variability; it does not alone prove non-stationarity of a geographic process.

## Sample data

`sample_data/geolaws_demo.geojson` contains 36 synthetic EPSG:3857 observation points with four environmental fields and a continuous target. See `sample_data/README.md` for a complete demonstration.

## Validation and limitations

Run the dependency-light tests with:

```bash
python3 -m unittest discover -s tests -v
```

The tests cover numerical behaviour, rankings, leave-one-out exclusion, heterogeneity calculations, reports, sample data and package structure. QGIS API integration tests run only when the QGIS Python API is available.

This plugin performs exploratory neighbour-based analysis. It does not establish causation, replace model validation, or guarantee that an inferred value is suitable for a real-world decision. Missing values and constant environmental fields are rejected explicitly rather than silently removed.

## Public repository and maintainer

Maintainer: 余丹 (<1953720440@qq.com>).

- Source code and documentation: <https://github.com/Yudansyx/geosimilarity_compare>
- Bug reports and feature requests: <https://github.com/Yudansyx/geosimilarity_compare/issues>

See `PUBLISHING.md` for the official QGIS repository submission checklist. Inclusion in this source repository does not imply QGIS approval.

## License

GPL-3.0-or-later. See `LICENSE`.
