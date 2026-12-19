"""Exhaustive verification of the FED Simulator macro model (app.py).

Checks the model's economics: event probabilities, the steady-state fixed point, each
equation against its closed form (rate, QE, and forward-guidance channels), comparative
statics, the scoring/grading, and bounds over many random playthroughs.
Run:  python verify_model.py
"""
import random
import numpy as np

# import model functions without triggering the Streamlit UI
_src = open("app.py").read().split("# ----------------------------- session state")[0]
_g = {}
exec(_src, _g)
P = _g["P"]; EVENTS = _g["EVENTS"]; step = _g["step"]; health = _g["health"]
grade_for = _g["grade_for"]; GUIDANCE = _g["GUIDANCE"]; DIST = _g["DIST"]
credibility = _g["credibility"]

PASS, FAIL = "PASS", "FAIL"
results = []
def check(name, cond, detail=""):
    results.append(bool(cond))
    print(f"  [{PASS if cond else FAIL}] {name}" + (f"  — {detail}" if detail else ""))

ZERO = dict(name="x", desc="", supply=0.0, demand=0.0)
def no_noise():
    random.random = lambda: 0.5            # makes every (random()-0.5) term exactly 0

def base_state(**kw):
    s = dict(inf=2.0, une=4.5, gdp=2.0, rate=2.5, qe=0.0, guide=1.0, gap=0.0, expInf=2.0, cred=100.0)
    s.update(kw); return s

print("=" * 68)
print("1. EVENTS, LEVERS & CONSTANTS")
print("=" * 68)
total_p = sum(e["p"] for e in EVENTS)
check("event probabilities sum to 1.0", abs(total_p - 1.0) < 1e-9, f"sum={total_p}")
check("every event has supply & demand fields",
      all("supply" in e and "demand" in e for e in EVENTS))
check("advance distances (1Q, 1Y, 5Y + auto-until-trouble)",
      DIST["1 quarter"] == 1 and DIST["1 year"] == 4 and DIST["5 years"] == 20 and
      any(v == "auto" for v in DIST.values()))
check("forward-guidance stances Dovish<Neutral<Hawkish",
      GUIDANCE["Dovish"] < GUIDANCE["Neutral"] < GUIDANCE["Hawkish"])
check("targets are 2% inflation / 4.5% unemployment / 0.5 neutral real rate",
      P["piStar"] == 2.0 and P["uStar"] == 4.5 and P["rNeutral"] == 0.5)
check("rate sensitivity (isRate) and Phillips slope are meaningfully large",
      P["isRate"] >= 0.4 and P["phillips"] >= 0.45, f"isRate={P['isRate']} phillips={P['phillips']}")
# dynamic stability: the linear (gap, expInf) map must have dominant eigenvalue < 1 so a
# sustained (fixed) policy rate produces a bounded response, not an explosive spiral.
M = np.array([[P["isPersist"], P["isRate"]],
              [P["expAnchor"]*P["phillips"], 1 - P["reanchor"]]])
eig = float(np.max(np.abs(np.linalg.eigvals(M))))
check("system is dynamically stable (dominant eigenvalue < 1)", eig < 1.0, f"eig={eig:.3f}")

print("\n" + "=" * 68)
print("2. STEADY STATE (neutral rate, no QE, neutral guidance, no shocks)")
print("=" * 68)
no_noise()
nxt = step(base_state(), ZERO)
check("inflation stays at 2.0%", abs(nxt["inf"] - 2.0) < 1e-9, f"{nxt['inf']}")
check("unemployment stays at 4.5%", abs(nxt["une"] - 4.5) < 1e-9, f"{nxt['une']}")
check("GDP growth stays at potential 2.0%", abs(nxt["gdp"] - 2.0) < 1e-9, f"{nxt['gdp']}")
check("output gap stays at 0", abs(nxt["gap"]) < 1e-9, f"{nxt['gap']}")
check("expected inflation stays anchored at 2.0%", abs(nxt["expInf"] - 2.0) < 1e-9)
s = base_state()
for _ in range(40):
    s = step(s, ZERO)
check("stable over 40 quarters (no drift)", abs(s["inf"] - 2.0) < 1e-6 and abs(s["une"] - 4.5) < 1e-6)

print("\n" + "=" * 68)
print("3. EACH EQUATION vs ITS CLOSED FORM (rate + QE + guidance, deterministic)")
print("=" * 68)
no_noise()
s = base_state(inf=3.1, une=5.2, gdp=1.4, rate=4.0, qe=50.0, guide=2.2, gap=-0.6, expInf=2.7)
ev = dict(name="x", desc="", supply=0.8, demand=-0.5)
n = step(s, ev)
real_rate = s["rate"] - s["expInf"]
real_gap = real_rate - P["rNeutral"]
qe_push = P["qeImpact"] * s["qe"]
gap_exp = P["isPersist"]*s["gap"] - P["isRate"]*real_gap + qe_push + ev["demand"]
inf_exp = s["expInf"] + P["phillips"]*s["gap"] + ev["supply"]
une_exp = P["uStar"] - P["okun"]*gap_exp
gdp_exp = P["potential"] + (gap_exp - s["gap"])
exp_inf_exp = (s["expInf"] + P["expAnchor"]*(inf_exp - s["expInf"])
               + s["guide"]*P["reanchor"]*(P["piStar"] - s["expInf"]))
check("IS curve: gap = persist·gap − isRate·realGap + QE + demand",
      abs(n["gap"] - round(gap_exp, 2)) < 1e-9, f"{n['gap']} vs {round(gap_exp,2)}")
check("Phillips: inflation uses PRIOR gap + expInf + supply",
      abs(n["inf"] - round(inf_exp, 2)) < 1e-9, f"{n['inf']} vs {round(inf_exp,2)}")
check("Okun: unemployment = u* − okun·newgap", abs(n["une"] - round(max(0.5, une_exp), 2)) < 1e-9)
check("GDP growth = potential + Δgap", abs(n["gdp"] - round(gdp_exp, 2)) < 1e-9)
check("adaptive expectations w/ guidance re-anchor match formula",
      abs(n["expInf"] - round(exp_inf_exp, 2)) < 1e-9, f"{n['expInf']} vs {round(exp_inf_exp,2)}")
check("unemployment floored at 0.5%", step(base_state(gap=20), ZERO)["une"] >= 0.5)

print("\n" + "=" * 68)
print("4. COMPARATIVE STATICS — each lever behaves like the real tool")
print("=" * 68)
no_noise()
b = base_state()
check("rate HIKE (6%) cools gap & raises unemployment",
      step({**b, "rate": 6.0}, ZERO)["gap"] < 0 and step({**b, "rate": 6.0}, ZERO)["une"] > 4.5)
check("rate CUT (0%) heats gap & lowers unemployment",
      step({**b, "rate": 0.0}, ZERO)["gap"] > 0 and step({**b, "rate": 0.0}, ZERO)["une"] < 4.5)
# QE channel
check("QE (+100) stimulates (gap>0) even at neutral rate", step({**b, "qe": 100.0}, ZERO)["gap"] > 0)
check("QT (−100) restricts (gap<0) even at neutral rate", step({**b, "qe": -100.0}, ZERO)["gap"] < 0)
# forward guidance channel: with inflation expectations elevated, hawkish pulls them down harder
hi = base_state(inf=5.0, expInf=5.0)
ex_h = step({**hi, "guide": GUIDANCE["Hawkish"]}, ZERO)["expInf"]
ex_d = step({**hi, "guide": GUIDANCE["Dovish"]}, ZERO)["expInf"]
check("HAWKISH guidance lowers inflation expectations faster than DOVISH", ex_h < ex_d,
      f"hawk {ex_h} < dove {ex_d}")
# player impact: a sustained 2%-above-neutral hike for 2 years must move things a lot
s = base_state()
for _ in range(8):
    s = step({**s, "rate": 4.5}, ZERO)
check("sustained +2% hike (2y) produces a sizable slowdown (unemp rises >0.8pt)",
      s["une"] - 4.5 > 0.8, f"Δunemp={s['une']-4.5:.2f}")
check("sustained +2% hike (2y) pulls inflation clearly below target",
      s["inf"] < 1.5, f"inf={s['inf']:.2f}")

print("\n" + "=" * 68)
print("5. SCORING & GRADING")
print("=" * 68)
check("perfect economy scores 100", health(dict(inf=2.0, une=4.5)) == 100)
check("health = 100 − 9·(Δinf)² − 7·(Δune)²",
      health(dict(inf=4.0, une=4.5)) == round(100 - 9*4) and
      health(dict(inf=2.0, une=6.5)) == round(100 - 7*4))
check("health never below 0", health(dict(inf=20, une=20)) == 0)
check("health is an int", isinstance(health(dict(inf=2.3, une=4.7)), int))
check("grade thresholds A≥90, B≥80, C≥68, D≥55, else F",
      grade_for(90)[0]=="A" and grade_for(89)[0]=="B" and grade_for(80)[0]=="B" and
      grade_for(79)[0]=="C" and grade_for(68)[0]=="C" and grade_for(67)[0]=="D" and
      grade_for(55)[0]=="D" and grade_for(54)[0]=="F")
check("grades monotonic in score",
      [list("FDCBA").index(grade_for(v)[0]) for v in range(0, 101)] ==
      sorted(list("FDCBA").index(grade_for(v)[0]) for v in range(0, 101)))

print("\n" + "=" * 68)
print("6. FED CREDIBILITY (the second objective)")
print("=" * 68)
no_noise()
check("prudent neutral policy holds credibility at 100",
      credibility(100.0, 2.5, 0.0, 2.0) == 100.0)
s = base_state()
for _ in range(40):
    s = step({**s, "rate": 2.5}, ZERO)
check("credibility stays at 100 over 40q of prudent neutral play", s["cred"] == 100.0, f"cred={s['cred']}")
# erosion channels (each should pull credibility below the +heal baseline)
base_c = 100.0
check("near-zero rate erodes credibility (lost policy space)",
      credibility(base_c, 0.0, 0.0, 2.0) < base_c)
check("negative real rate erodes credibility (asset froth)",
      credibility(base_c, 1.0, 0.0, 3.0) < base_c)              # real = -2
check("heavy QE erodes credibility (balance-sheet risk)",
      credibility(base_c, 2.5, 100.0, 2.0) < base_c)
check("heavy QT also erodes credibility (abs balance sheet)",
      credibility(base_c, 2.5, -100.0, 2.0) < base_c)
check("un-anchored expectations erode credibility",
      credibility(base_c, 2.5, 0.0, 5.0) < base_c)
check("credibility clamped to [0,100]",
      credibility(0.0, 0.0, 100.0, 8.0) >= 0.0 and credibility(100.0, 2.5, 0.0, 2.0) <= 100.0)
# the headline tradeoff: easy money can keep jobs up short-term while draining credibility
s = base_state()
for _ in range(10):
    s = step({**s, "rate": 0.0}, ZERO)                           # sustained ZIRP
check("sustained ZIRP drains credibility well below 100", s["cred"] < 60, f"cred={s['cred']:.0f}")

print("\n" + "=" * 68)
print("7. BOUNDS OVER MANY RANDOM PLAYTHROUGHS (all 3 levers randomized)")
print("=" * 68)
import importlib, random as _rr
importlib.reload(_rr)
_g["random"] = _rr
exec(_src, _g)
step2, health2 = _g["step"], _g["health"]
def roll_event():
    r, acc = _rr.random(), 0.0
    for e in EVENTS:
        acc += e["p"]
        if r <= acc:
            return dict(name=e["name"], desc="", supply=e["supply"]+(_rr.random()-0.5)*0.4,
                        demand=e["demand"]+(_rr.random()-0.5)*0.4)
    return dict(name="q", desc="", supply=0.0, demand=0.0)

finite = True; bad = 0; credbad = 0; scores = []
for _ in range(300):
    s = base_state()
    for _ in range(40):                                   # open-ended play, 40 quarters
        s["rate"] = _rr.uniform(0, 12)
        s["qe"] = _rr.uniform(-100, 100)
        s["guide"] = _rr.choice(list(GUIDANCE.values()))
        s = step2(s, roll_event())
        if not all(np.isfinite(v) for v in s.values() if isinstance(v, (int, float))):
            finite = False
        h = health2(s); scores.append(h)
        if not (0 <= h <= 100): bad += 1
        if not (0 <= s["cred"] <= 100): credbad += 1
        if s["une"] < 0: finite = False
check("all state values stay finite across 300×40 random steps (3 levers)", finite)
check("health always in [0,100] across ~12,000 observations", bad == 0,
      f"min={min(scores)} max={max(scores)}")
check("credibility always in [0,100] across ~12,000 observations", credbad == 0)

print("\n" + "=" * 68)
total_ok = sum(results)
print(f"RESULT: {total_ok}/{len(results)} checks passed")
print("=" * 68)
raise SystemExit(0 if all(results) else 1)
