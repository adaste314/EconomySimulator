# FED Simulator 🏦

You *are* the Federal Reserve. Each quarter you set the federal funds rate and try to
steer a living economy toward the **dual mandate**: ~2% inflation and ~4.5% unemployment.
Random shocks (oil spikes, credit crunches, tech booms, fiscal stimulus) keep every run
different. Survive a 6-year term and get graded on your average economic health.

## Run it — two ways

**1. Browser (zero install).** No build step, no dependencies — just open the file:

```bash
open index.html        # or double-click index.html in Finder
```

**2. Streamlit (Python).** Same model and scoring, rebuilt with Streamlit widgets and
Altair charts:

```bash
pip install -r requirements.txt
streamlit run app.py
```

## How the model works
A small, teachable discrete-time macro model on quarterly steps — tuned for playability,
not forecasting:

- **IS curve** — the output gap responds to the *real* interest rate gap (your rate minus
  expected inflation, relative to a neutral real rate). Raise rates → cool demand.
- **Okun's law** — unemployment moves inversely to the output gap.
- **Phillips curve** (expectations-augmented) — inflation = expected inflation +
  slope × output gap + supply shock.
- **Adaptive expectations** — expected inflation chases realized inflation but is slowly
  re-anchored toward the 2% target.

## Scoring
A health index of 0–100: starts at 100 and falls with the square of how far inflation
drifts from 2% and unemployment from 4.5%. Your term grade (A–F) is the average health
across all quarters.

## Tips
- Watch the **real rate** readout — that's what actually moves the economy.
- A supply shock (cost-push inflation) is the hard case: fighting it with rate hikes
  risks a recession. Welcome to stagflation.
- Hitting the brakes too hard spikes unemployment; too soft and inflation runs away.
