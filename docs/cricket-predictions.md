# T20 prediction models

Two **statistical estimates** for 20-over T20 cricket (men's and women's), built with
scikit-learn from Cricsheet ball-by-ball data. They are labelled as estimates everywhere
they appear, and the live model card (`GET /api/v1/cricket/predictions/model`, or the
Predictions page) always shows the figures of the models actually being served.

| Model | Predicts | Inputs |
|---|---|---|
| Projected total | final first-innings total: middle estimate + likely range | balls, runs, wickets, run rate, runs & wickets in the last 5 overs, men's/women's |
| Chase win probability | chance the chasing side wins | runs needed, balls left, wickets left, men's/women's |

## Training data
- Eligible matches only: T20, 20 scheduled six-ball overs, no rain rule (D/L), a result,
  and (for the chase) a full 20-over target. Ties are left out of the chase model.
  The models are only ever applied to matches meeting the same rules.
- One training row per legal ball. Finished states (target reached, all out, overs used
  up) are decided by the rules, not the models.
- Recent seasons count more (a match's weight halves every 4 years back) because T20
  scoring has risen over time.

## How accuracy is measured (no leakage)
- The most recent ~20% of matches by date (2025-09-03 – 2026-12-16,
  1,326 matches) are held out; the models are trained only on earlier
  matches (2005-02-17 – 2025-09-02, 5,278 matches).
  A match is never split between the two sets.
- Each model is compared with a simple baseline. After evaluation the served models are
  refitted on all eligible matches with the same settings.

## Results (model t20-v1, trained 2026-12-17)

**Projected total** — average error 18.4 runs (current run rate continued: 24.3).

| Point in innings | Model error (runs) | Run-rate rule |
|---|---|---|
| after 6 overs | 13.1 | 14.6 |
| after 10 overs | 10.3 | 11.4 |
| after 15 overs | 6.6 | 7.2 |
| after 18 overs | 4.2 | 4.1 |

The model helps most early on; **after about 18 overs the simple run-rate rule is as good.**
The likely range (7.5th–92.5th percentile) contained the real total
82% of the time (average width 61 runs).

**Chase win probability** — log loss 0.3355 (logistic-regression baseline
0.3691), Brier score 0.1096 (baseline 0.1197),
correct side at the 50% mark 84% of the time.

| Model said | Average said | Chasing side actually won | Situations |
|---|---|---|---|
| 0–10% | 3% | 2% | 40,357 |
| 10–20% | 15% | 16% | 11,743 |
| 20–30% | 25% | 29% | 9,581 |
| 30–40% | 35% | 38% | 8,429 |
| 40–50% | 45% | 46% | 7,177 |
| 50–60% | 55% | 55% | 6,166 |
| 60–70% | 65% | 63% | 6,522 |
| 70–80% | 75% | 73% | 7,364 |
| 80–90% | 85% | 81% | 8,744 |
| 90–100% | 98% | 98% | 26,787 |

## Limitations
- Uses only the match state (runs, balls, wickets) and men's/women's cricket: it does not know the teams, players, venue, pitch or weather.
- Trained on 20-over T20 matches without rain interruptions; not applied to other formats.
- Historical charts replay matches the model was trained on, so they look more certain than a live forecast would be. The hold-out figures are the honest accuracy.
- A statistical estimate, not a guarantee and not betting advice.

## Retraining
```bash
cd backend
python -m app.cricket.ml   # ~5 minutes on the full T20 data; writes backend/models/
```
Model files are not committed (they are rebuilt from the data). The API answers 503 with
this instruction if they are missing, or if they were saved by a different scikit-learn
version. Models load only from `MODEL_DIR`, never from user input, because model files
are pickles and loading one can run code.
