# FED Simulator 🏦

You *are* the Federal Reserve. Each quarter you set your **policy stance** and try to steer
a living economy toward the **dual mandate**: ~2% inflation and ~4.5% unemployment. Random
shocks (oil spikes, credit crunches, tech booms, fiscal stimulus) keep every run different.
Play as long as you like, then **finalize** to be graded on your average economic health.

## Run it two ways

**1. Browser (zero install).** No build step, no dependencies. Just open the file:

```bash
open index.html        # or double-click index.html in Finder
```

**2. Streamlit (Python).** Same model and scoring, rebuilt with Streamlit widgets and
Altair charts:

```bash
pip install -r requirements.txt
streamlit run app.py
```

## Your policy toolkit
Three real Fed levers, each a distinct channel:

- **Federal funds rate**, the primary tool. The economy responds to the *real* rate (your
  rate minus expected inflation). Raise it to cool demand, cut it to stimulate.
- **Balance sheet (QE / QT).** Quantitative easing adds demand stimulus even when rates are
  near zero; quantitative tightening drains it. Your tool at the zero lower bound.
- **Forward guidance (Dovish / Neutral / Hawkish),** your credibility. Hawkish guidance
  re-anchors inflation *expectations* to target faster, making disinflation cheaper in jobs.

## Advancing time
Pick how far to jump with the dropdown next to **Advance**:

- **1 quarter**, **1 year**, or **5 years** holds your current stance for that many quarters.
- **Until trouble ⚠** auto-runs quarter by quarter and pauses the moment you're needed:
  health drops too low, inflation or unemployment leaves its comfort band, or a major adverse
  shock is about to hit.

There's no fixed term. Hit **🏁 Finalize** whenever you want your grade.

## How the model works
A small, teachable discrete-time macro model on quarterly steps, tuned so policy has strong,
visible impact while staying dynamically stable (the system's dominant eigenvalue is ~0.97,
so a sustained rate gives a large *bounded* response, never an explosive spiral):

- **IS curve.** The output gap responds to the real-rate gap plus the balance-sheet push.
- **Okun's law.** Unemployment moves inversely to the output gap.
- **Phillips curve** (expectations-augmented): inflation = expected inflation +
  slope × output gap + supply shock.
- **Adaptive expectations.** Expected inflation chases realized inflation and re-anchors
  toward 2%; forward guidance scales how strongly it re-anchors.

## Two objectives, optimize both
There are **two** scores, and your final grade averages them:

- **Economic health (0 to 100):** the dual mandate. Starts at 100 and falls with the square
  of how far inflation drifts from 2% and unemployment from 4.5%.
- **Fed credibility (0 to 100):** the Fed's institutional health, i.e. the cost easy money
  hides. Prudent neutral policy holds it at 100; it erodes with **near-zero rates** (no policy
  space), **negative real rates** (asset froth), **heavy QE/QT** (balance-sheet risk), and
  **un-anchored inflation expectations**.

The tension is real: cheap money can flatter the economy (low unemployment, decent growth)
for a while, but it quietly drains credibility, and to fight a recession you must ease,
sacrificing credibility, then normalize to rebuild it. Chasing a high economic score alone
will tank your overall grade.

## Tips
- Watch the **real rate** readout. That's what actually moves the economy.
- A supply shock (cost-push inflation) is the hard case: fighting it with rate hikes risks a
  recession. Lean on **hawkish guidance** to tame expectations more cheaply.
- Don't set-and-forget an extreme rate for years. The real rate climbs as inflation falls,
  and you'll spiral into a deep recession. Use **Until trouble** to stay responsive.

## Verification
`verify_model.py` runs 44 checks: steady state, every equation against its closed form (rate,
QE, and guidance channels), dynamic stability, comparative statics, scoring and grading, the
Fed-credibility channels, and bounds over hundreds of random playthroughs. Run
`python verify_model.py`.
