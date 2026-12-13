# Publishing checklist

This source tree is configured for public release by 余丹.

## Release information already configured

- Author and maintainer contact are populated in `metadata.txt`.
- Homepage: https://github.com/Yudansyx/geosimilarity_compare#readme
- Public source repository: https://github.com/Yudansyx/geosimilarity_compare
- Issue tracker: https://github.com/Yudansyx/geosimilarity_compare/issues
- English description, icon, README, sample data and full GPL-3.0 license text are included.

## Before uploading to QGIS

1. Upload this unzipped `geosimilarity_compare` source directory to the public repository. Do not upload only a ZIP file.
2. Confirm that the source in the repository is identical to the source in `geosimilarity_compare.zip`.
3. Install the ZIP in QGIS and run all three Processing tools with the included sample data. Save screenshots of successful runs.
4. Test on additional supported desktop platforms where possible. Do not claim cross-platform verification that was not performed.
5. Submit `geosimilarity_compare.zip` through the QGIS Python Plugin Repository and retain the actual security-scan and review responses.
6. For subsequent releases, update `CHANGELOG.md` and increment `version` in `metadata.txt` before packaging again.

The ZIP must remain below 25 MB and contain no binaries, hidden cache directories, `__pycache__`, `.git` or `__MACOSX` entries.

Official references:

- https://plugins.qgis.org/docs/publish
- https://plugins.qgis.org/docs/approval
- https://docs.qgis.org/latest/en/docs/pyqgis_developer_cookbook/plugins/releasing.html
