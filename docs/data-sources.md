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

## Cricsheet (imported since M2)
- Licence: JSON match data under the Open Data Commons Attribution License v1.0
  (https://opendatacommons.org/licenses/by/1-0/), per https://cricsheet.org/licensing/
  (checked 2026-12-17). No exact credit string is prescribed; we use the text stored in
  `data_source.attribution` (slug `cricsheet`) and state that the data was converted.
- Format: JSON v1.x (https://cricsheet.org/format/json/); files with other major versions are rejected.
- Identity: people and venues are keyed by Cricsheet registry ids, never by name.
- Imported: match info, outcome, squads, innings, every delivery, wickets and fielders,
  innings-level penalty runs (added to that innings' total and shown under extras — verified
  against the stated result margins of matches where they occur).
- Rejected on import (reported, not guessed): files where two different players in one
  match share a name (their deliveries can't be told apart), e.g. match 1229824.
- Known source discrepancies: in a handful of matches (e.g. 1318396, 1536405, 1495657,
  1506668) the stated winning margin differs by 1 run from the totals implied by the
  ball-by-ball record. MatchIQ shows the ball-by-ball totals and the stated result as-is.
- Not imported yet: officials, player of the match, DRS reviews, powerplays,
  substitutions/replacements, bowl-outs, miscounted overs.
- Note: Cricsheet withholds some matches; coverage is whatever the downloaded archive contains.
- Test fixture `backend/tests/fixtures/cricsheet/1525667.json` is redistributed with a NOTICE.
