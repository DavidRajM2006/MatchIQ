<h1 align="center">MatchIQ</h1>

<p align="center">
  Football and cricket analytics: match centres, player statistics, win predictions,
  live scores and an AI assistant that answers from the data.
</p>

<p align="center">
  <a href="https://github.com/DavidRajM2006/MatchIQ/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/DavidRajM2006/MatchIQ/actions/workflows/ci.yml/badge.svg"></a>
  <a href="LICENSE"><img alt="Licence: MIT" src="https://img.shields.io/badge/licence-MIT-059669"></a>
  <img alt="Python 3.12+" src="https://img.shields.io/badge/Python-3.12%2B-3776AB?logo=python&logoColor=white">
  <img alt="React 19" src="https://img.shields.io/badge/React-19-149ECA?logo=react&logoColor=white">
  <img alt="PostgreSQL 17" src="https://img.shields.io/badge/PostgreSQL-17-4169E1?logo=postgresql&logoColor=white">
</p>

![Run progression and runs per over, 2024 T20 World Cup final](docs/images/cricket-charts.png)

MatchIQ runs on your own computer. The code is here; the match data is not, because it belongs to
its providers. You download the seasons you want with the commands below.

## Features

**Cricket** (Cricsheet, ball by ball)
- Scorecards, partnerships, run progression and runs-per-over charts
- Player careers by format, leaderboards, comparisons, team head-to-heads and venue records
- T20 projected totals and chase win probability, with their measured accuracy on the page

**Football** (StatsBomb Open Data)
- Match pages with expected goals (xG), shot maps, timelines, formations and line-ups
- League tables, tournaments, leaderboards, player and team profiles
- An event explorer, including 360° player positions where available

**Both sports**
- Live scores, paced to fit a free API plan and always showing how old they are
- "Ask MatchIQ": an AI assistant that can only answer through read-only statistics tools
- Every page states its data source and whether the data is historical or live

## Screenshots

| Player career | T20 prediction accuracy |
|---|---|
| ![Virat Kohli's career by format](docs/images/cricket-player.png) | ![Prediction models compared with simple rules](docs/images/predictions.png) |
| **2022 World Cup final: shots and xG** | **Premier League 2015/16** |
| ![Shot map and expected goals](docs/images/football-charts.png) | ![League table and top players](docs/images/football-season.png) |

Cricket data: [Cricsheet](https://cricsheet.org) (ODC-BY 1.0). Football data provided by StatsBomb:

<img src="frontend/public/statsbomb-logo.png" alt="StatsBomb" width="180">

## How it is built

| Part | Technology |
|---|---|
| API | Python, FastAPI, SQLAlchemy 2, Pydantic, Alembic |
| Database | PostgreSQL 17 |
| Website | React 19, TypeScript, Vite, Tailwind CSS, TanStack Query, Recharts |
| Predictions | scikit-learn |
| Assistant | Claude API with tool use and streamed answers |
| Quality | pytest, Vitest, strict mypy, Ruff, Oxlint, GitHub Actions |

```mermaid
flowchart LR
 " "   C[Cricsheet files] --> I[Importers and checks]
  S[StatsBomb files] --> I
  I --> DB[(PostgreSQL)]
  DB --> API[FastAPI]
  H[Live score provider] --> API
  API <--> A[Claude API]
  API --> W[React website]
```

Cricket and football are separate modules that never import each other, which automated tests
enforce. More in [docs/architecture.md](docs/architecture.md).

## Getting started

You need [Docker](https://www.docker.com/products/docker-desktop/), Python 3.12 or 3.13 and
Node.js 22 or newer.

**1. Get the code and start the database**

```bash
git clone https://github.com/DavidRajM2006/MatchIQ.git
cd MatchIQ
cp .env.example backend/.env
docker compose up -d
```

**2. Set up the backend**

```bash
cd backend
python -m venv .venv
source .venv/bin/activate          # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -e ".[dev]"
alembic upgrade head
```

**3. Import some matches** (still in `backend`)

```bash
# Cricket: download a JSON archive from https://cricsheet.org/downloads/ into data/raw/, then
python -m app.cricket.ingest ../data/raw/ipl_json.zip
python -m app.cricket.ingest.register        # full names, so "Virat Kohli" finds V Kohli

# Football: read StatsBomb's terms first (docs/data-sources.md), then for the 2022 World Cup
python -m app.football.ingest download --season 43/106
python -m app.football.ingest import
```

**4. Start the API and the website**, in two terminals

```bash
uvicorn app.main:app --reload                # in backend/
npm install && npm run dev                   # in frontend/
```

Open http://localhost:5173. On Windows, double-clicking `start.cmd` does step 4 from then on.

<details>
<summary><b>More data and optional features</b></summary>

- **All football seasons:** `python -m app.football.ingest download --all` then `import`. About 16 GB
  of files, an 11 GB database and a few hours. `python -m app.football.ingest list` shows the seasons.
- **Predictions:** `python -m app.cricket.ml` trains the models from your imported T20 matches.
  The published accuracy figures come from the full Cricsheet T20 archive (`t20s_json.zip`) plus the IPL.
- **Live scores:** add a free Highlightly key to `backend/.env`. See [docs/live-scores.md](docs/live-scores.md).
- **AI assistant:** add a Claude API key to `backend/.env`; usage is billed to your own account.
  See [docs/assistant.md](docs/assistant.md).

</details>

## Documentation

- [Architecture](docs/architecture.md) and [design decisions](docs/adr/)
- [API reference](docs/api.md)
- How the numbers are calculated: [cricket](docs/cricket-statistics.md), [football](docs/football-statistics.md), [T20 predictions](docs/cricket-predictions.md)
- [Data sources and licences](docs/data-sources.md), [live scores](docs/live-scores.md), [AI assistant](docs/assistant.md)
- [Contributing](CONTRIBUTING.md)

## Licence and data

The code is released under the [MIT licence](LICENSE). **That does not cover the data or the
StatsBomb logo**, which remain under their owners' terms:

- **Cricsheet:** Open Data Commons Attribution License. One match file is included as a test fixture.
- **StatsBomb Open Data:** non-commercial use with credit and logo; the data may not be redistributed.
  No StatsBomb data is included here. If you host MatchIQ publicly, set `FOOTBALL_EVENT_EXPLORER=false`.
- **Highlightly:** live data may be shown to your users but not supplied to others, for example through
  your own API. Protect or disable the live endpoints before hosting publicly.

Details are in [docs/data-sources.md](docs/data-sources.md). MatchIQ is an independent project, not
affiliated with or endorsed by these providers. Predictions are statistical estimates, not betting advice.
