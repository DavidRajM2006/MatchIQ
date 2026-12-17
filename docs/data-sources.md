# Data sources & data policy

## Rules
1. Never fabricate real-world statistics. If a number is shown as real, it came from a
   source listed here and the row links to it via `data_source_id`.
2. Every dataset is labelled `sample` (synthetic demo data), `historical` (real, completed
   matches) or `live` (fetched from an API, may change). The UI shows this label.
3. Licence terms are read and recorded **before** a source is imported. Attribution text is
   stored in the `data_source` table and shown in the app.
4. No scraping of sites whose terms of use forbid it.
5. Raw downloads go in `data/raw/` (gitignored). Only small synthetic files live in `data/sample/`.

## Candidate sources (licences to be verified at the milestone that uses them)
| Sport | Source | Kind | Planned milestone |
|---|---|---|---|
| Cricket | Cricsheet ball-by-ball data | historical | M2 |
| Football | StatsBomb Open Data | historical | M4 |
| Football | football-data.co.uk results CSVs | historical | M4 (optional) |
| Both | A free-tier live API (TBD) behind an adapter | live | M8 |

Licence details, exact attribution wording and version/date of each download will be
recorded here when the source is actually imported.
