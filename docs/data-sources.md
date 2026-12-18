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
| Football | StatsBomb Open Data | historical | M4 (imported, see below) |
| Football | football-data.co.uk results CSVs | historical | M4 (optional) |
| Both | Highlightly (free Basic plan) | live | M8 (in use, see below) |

Licence details, exact attribution wording and version/date of each download will be
recorded here when the source is actually imported.

## Cricsheet (imported since M2)
- Licence: JSON match data under the Open Data Commons Attribution License v1.0
  (https://opendatacommons.org/licenses/by/1-0/), per https://cricsheet.org/licensing/
  (checked 2026-12-17). No exact credit string is prescribed; we use the text stored in
  `data_source.attribution` (slug `cricsheet`) and state that the data was converted.
- Format: JSON v1.x (https://cricsheet.org/format/json/); files with other major versions are rejected.
- Identity: people and venues are keyed by Cricsheet registry ids, never by name.
- People register (https://cricsheet.org/register/, `people.csv` and `names.csv`, same
  ODC-BY licence, checked 2026-12-17): adds unique names and alternative names for search.
  Only people already imported are updated.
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

## StatsBomb Open Data (football, since M4)
- Source: https://github.com/hudl/open-data (formerly statsbomb/open-data; events, lineups, matches, competitions; JSON).
- Licence: **StatsBomb Public Data User Agreement** (version updated 8 Sep 2023, read 2026-12-17).
  It is *not* an open licence. What it means for MatchIQ:
  - Analysis based on the data may be published, but it must be credited to StatsBomb **with
    the StatsBomb logo** (clause 1.4). Football pages show `StatsBombCredit`, which displays
    `frontend/public/statsbomb-logo.png`: the official "colour positive" logo from the
    repository's `img/` folder, resized to 480 px wide and otherwise unchanged.
  - The data itself must not be redistributed, edited, sold or given to third parties
    (clause 1.2.1) and not used commercially (1.2.2). So raw files are never committed
    (`data/raw/` is gitignored), test fixtures are **invented** matches in StatsBomb's format
    (`backend/tests/football_factory.py`).
  - The **event explorer** (`/matches/{id}/events`, `/events/{idx}/360`, shot freeze frames)
    serves each event's fields as StatsBomb gives them. That is fine for personal,
    non-commercial use on your own machine, but on a public server it would let anyone copy
    the dataset, so it can be switched off with `FOOTBALL_EVENT_EXPLORER=false` (the website
    then hides it). **Turn it off for any public deployment (M9).** Everything else the API
    serves is derived statistics.
  - The agreement mentions registering at https://www.statsbomb.com/resource-centre (clause 2.2).
    The open-data files themselves are public on GitHub and need no account or Hudl licence
    (the Hudl StatsBomb login is the paid product). No personal details are submitted on the
    owner's behalf.
  - **Public deployment (M9)** needs a check beyond the switch above: the shot-level endpoint
    returns per-shot locations and xG, which is analysis output, but a public API must not
    become a way to copy the dataset.
- Known quirks of the files:
  - Team names can differ between files for the same team id: the match list says
    "Manchester United W" or a club's later name ("SC Delhi") where the events and lineups say
    "Manchester United" or "Hyderabad". The importer matches teams by StatsBomb id and shows
    the match-list name.
  - The 360 file for match 3845506 is corrupt at the source (a run of blank space in the
    middle of the JSON, checked 2026-12-18), so that match is imported without 360 data.
- Size: all 80 seasons (3,961 matches, 426 with 360 data) are about 16 GB of JSON; the
  database grows by roughly the same.
- Import checks: Pydantic validation of every file; each match's goals are recomputed from the
  events (own goals credited to the benefiting team, shoot-out kicks separate) and must equal
  the official score, otherwise the match is rejected. Re-import skips matches whose
  `last_updated` is unchanged.

## Highlightly (live scores, both sports, since M8)
- Source: https://highlightly.net, free Basic plan: 100 requests per day for each sport, one API key.
- Terms: https://highlightly.net/terms/ ("last updated November 3, 2026", read 2026-12-18). We may
  store the data and display it to users of our own application. We may **not** resell it or supply
  it to others, including through our own API, exports or downloads, or use it for gambling.
- What that means for MatchIQ: `/cricket/live` and `/football/live` exist for MatchIQ's own website
  only. On a local machine nobody else can reach them. **Before a public deployment (M9)** decide how
  to stop other programs using them, or leave the key out, which switches live scores off.
- Attribution: none is prescribed; we credit Highlightly on each live page.
- Not mixed with statistics: responses are kept only in `live_page` (deleted after 3 days) and never
  reach the player, team or match tables, the prediction models or the AI assistant.
- Wording: the provider files all first-class cricket as "TEST" and all one-day cricket as "ODI", so
  we show "Multi-day" and "One-day" instead of implying an international.
- "No live coverage" means the provider may not be updating that match; we show it under "Other".
- Days are UTC days. How often scores update: [live-scores.md](live-scores.md).
