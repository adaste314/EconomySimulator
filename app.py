"""FED Simulator, Streamlit edition.

You are the Federal Reserve. Each quarter you set your policy stance (the federal funds
rate, the balance sheet via QE/QT, and forward guidance) and steer a living economy toward
the dual mandate (~2% inflation, ~4.5% unemployment). Play as many quarters as you like,
then finalize to get graded. Same macro model as the HTML version.

Run:  streamlit run app.py
"""
import random
import numpy as np
import pandas as pd
import altair as alt
import streamlit as st

# ----------------------------- model parameters -----------------------------
# Tuned so policy has strong, visible impact while staying dynamically stable: the
# (gap, expInf) system's dominant eigenvalue is ~0.97, so a sustained rate produces a
# large but bounded response instead of an explosive spiral over long holds.
P = dict(piStar=2.0, uStar=4.5, potential=2.0, rNeutral=0.5,
         isPersist=0.72, isRate=0.45, okun=0.5, phillips=0.45,
         expAnchor=0.20, reanchor=0.20, qeImpact=0.012,
         # Fed-credibility erosion weights (the second objective)
         credHeal=1.5, credFroth=1.5, credSpace=1.2, credBS=3.0, credDrift=1.5,
         spaceFloor=1.5)  # nominal rate below this starts losing policy space
GUIDANCE = {"Dovish": 0.3, "Neutral": 1.0, "Hawkish": 2.2}   # multiplier on expectation re-anchoring
DIST = {"1 quarter": 1, "1 year": 4, "5 years": 20, "Until trouble ⚠": "auto"}
AUTO_CAP = 60          # max quarters a single auto-run will advance
HEALTH_FLOOR = 72      # auto-run pauses if health drops below this


def stop_reason(state, next_event):
    """Why an auto-run should pause and hand control back to the player (or None)."""
    if health(state) < HEALTH_FLOOR:
        return "the economy is struggling"
    if state.get("cred", 100) < 60:
        return f"Fed credibility is slipping ({state['cred']:.0f}/100)"
    if not (0.5 <= state["inf"] <= 4.0):
        return f"inflation left the comfort band ({state['inf']:.1f}%)"
    if not (3.0 <= state["une"] <= 6.5):
        return f"unemployment left the comfort band ({state['une']:.1f}%)"
    if next_event["name"] != "Quiet quarter" and (next_event["supply"] >= 0.8 or next_event["demand"] <= -0.8):
        return f"a major shock is pending: {next_event['name']}"
    return None

EVENTS = [
    dict(name="Oil supply shock", desc="OPEC cuts output. Energy prices spike in a cost-push inflation hit.", supply=+1.6, demand=-0.3, p=0.10),
    dict(name="Tech productivity boom", desc="A breakout in automation lifts potential output and cools prices.", supply=-1.1, demand=+0.6, p=0.10),
    dict(name="Consumer confidence surge", desc="Households open their wallets. Demand runs hot.", supply=0, demand=+1.4, p=0.11),
    dict(name="Credit crunch", desc="Banks tighten lending. Investment and demand pull back sharply.", supply=0, demand=-1.8, p=0.09),
    dict(name="Global recession", desc="Trading partners slump. Exports fall and demand sags.", supply=-0.2, demand=-1.5, p=0.08),
    dict(name="Fiscal stimulus", desc="Congress passes a spending package. Demand gets a jolt.", supply=0, demand=+1.2, p=0.09),
    dict(name="Supply chain snarl", desc="Shipping bottlenecks push goods prices up.", supply=+1.1, demand=-0.2, p=0.10),
    dict(name="Currency strength", desc="A strong dollar makes imports cheap, easing inflation.", supply=-0.8, demand=-0.3, p=0.08),
    dict(name="Quiet quarter", desc="No major headlines. The economy drifts on its own momentum.", supply=0, demand=0, p=0.25),
]


def roll_event():
    r, acc = random.random(), 0.0
    pick = EVENTS[-1]
    for e in EVENTS:
        acc += e["p"]
        if r <= acc:
            pick = e
            break
    return dict(name=pick["name"], desc=pick["desc"],
                supply=pick["supply"] + (random.random() - 0.5) * 0.4,
                demand=pick["demand"] + (random.random() - 0.5) * 0.4)


def credibility(prev, rate, qe, exp_inf):
    """The Fed's institutional-health stock (0-100). Erodes under reckless policy, heals
    under prudent neutral policy. This is the cost that the dual-mandate score ignores."""
    real = rate - exp_inf
    froth = max(0.0, P["rNeutral"] - real)          # negative real rate → bubble froth
    lowspace = max(0.0, P["spaceFloor"] - rate)     # near the zero bound → no ammunition
    bsrisk = abs(qe) / 100.0                         # balance-sheet distortion (QE or QT)
    drift = abs(exp_inf - P["piStar"])              # inflation expectations un-anchored
    erosion = (P["credFroth"]*froth + P["credSpace"]*lowspace
               + P["credBS"]*bsrisk + P["credDrift"]*drift)
    return max(0.0, min(100.0, prev + P["credHeal"] - erosion))


def step(state, ev):
    """Advance one quarter. Reads policy levers (rate, qe, guide) from the state."""
    real_rate = state["rate"] - state["expInf"]
    real_gap = real_rate - P["rNeutral"]                       # how restrictive rate policy is
    qe_push = P["qeImpact"] * state.get("qe", 0.0)             # QE(+)/QT(-) demand push
    gap = (P["isPersist"] * state["gap"] - P["isRate"] * real_gap
           + qe_push + ev["demand"] + (random.random() - 0.5) * 0.4)
    inf = state["expInf"] + P["phillips"] * state["gap"] + ev["supply"] + (random.random() - 0.5) * 0.3
    une = P["uStar"] - P["okun"] * gap
    gdp = P["potential"] + (gap - state["gap"])
    guide = state.get("guide", 1.0)                            # forward-guidance credibility
    exp_inf = (state["expInf"] + P["expAnchor"] * (inf - state["expInf"])
               + guide * P["reanchor"] * (P["piStar"] - state["expInf"]))
    cred = credibility(state.get("cred", 100.0), state["rate"], state.get("qe", 0.0), exp_inf)
    return dict(inf=round(inf, 2), une=round(max(0.5, une), 2), gdp=round(gdp, 2),
                rate=state["rate"], qe=state.get("qe", 0.0), guide=guide,
                gap=round(gap, 2), expInf=round(exp_inf, 2), cred=round(cred, 1))


def health(s):
    pen = 9.0 * (s["inf"] - P["piStar"]) ** 2 + 7.0 * (s["une"] - P["uStar"]) ** 2
    return max(0, round(100 - pen))


def grade_for(v):
    if v >= 90: return "A", "#38d39f"
    if v >= 80: return "B", "#38d39f"
    if v >= 68: return "C", "#ffb84d"
    if v >= 55: return "D", "#ffb84d"
    return "F", "#ff5f6d"


# ----------------------------- session state -----------------------------
def new_game():
    s0 = dict(inf=2.0, une=4.5, gdp=2.0, rate=2.5, qe=0.0, guide=1.0, gap=0.0, expInf=2.0, cred=100.0)
    st.session_state.state = s0
    st.session_state.hist = [dict(s0)]
    st.session_state.qtr = 0
    st.session_state.event = roll_event()
    st.session_state.log = ["Term begins. Inflation 2.0%, unemployment 4.5%. Steer well."]
    st.session_state.finalized = False
    st.session_state.pause_reason = None


if "state" not in st.session_state:
    new_game()


def advance(rate, qe, guide, n):
    ss = st.session_state
    if ss.finalized:
        return
    ss.pause_reason = None
    auto = n == "auto"
    cap = AUTO_CAP if auto else n
    for i in range(cap):
        ss.state["rate"] = rate
        ss.state["qe"] = qe
        ss.state["guide"] = guide
        ev = ss.event
        ss.state = step(ss.state, ev)
        ss.hist.append(dict(ss.state))
        ss.qtr += 1
        h = health(ss.state)
        amid = f" amid {ev['name']}" if ev["name"] != "Quiet quarter" else ""
        q, y = ((ss.qtr - 1) % 4) + 1, (ss.qtr - 1) // 4 + 1
        ss.log.insert(0, f"Q{q} Y{y}: rate {rate:.2f}%{amid}. → Inf {ss.state['inf']:.1f}%, "
                         f"Unemp {ss.state['une']:.1f}%, GDP {ss.state['gdp']:.1f}% · health {h}")
        ss.event = roll_event()
        if auto:
            reason = stop_reason(ss.state, ss.event)
            if reason:
                ss.pause_reason = f"Auto-run paused after {i + 1} quarter(s): {reason}."
                break
        else:
            ss.pause_reason = None


# ----------------------------- UI -----------------------------
st.set_page_config(page_title="FED Simulator", page_icon="🏦", layout="wide")
st.title("🏦 FED Simulator")
st.caption("You are the Federal Reserve. Set your policy stance each quarter and steer a living "
           "economy toward the dual mandate. Play as long as you like, then finalize.")

ss = st.session_state
s = ss.state
q, y = (ss.qtr % 4) + 1, ss.qtr // 4 + 1
fin = ss.finalized

c1, c2, c3, c4, c5, c6 = st.columns(6)
c1.metric("Inflation", f"{s['inf']:.1f}%", f"{s['inf']-2:+.1f} vs 2% target", delta_color="inverse")
c2.metric("Unemployment", f"{s['une']:.1f}%", f"{s['une']-4.5:+.1f} vs 4.5% natural", delta_color="inverse")
c3.metric("GDP Growth", f"{s['gdp']:.1f}%", f"{s['gdp']-2:+.1f} vs 2% potential")
c4.metric("Fed Funds", f"{s['rate']:.2f}%", "neutral ≈ 2.5%", delta_color="off")
c5.metric("Fed Credibility", f"{s.get('cred', 100):.0f}/100",
          "institutional health", delta_color="off")
c6.metric("Timeline", f"Q{q} · Y{y}", f"{ss.qtr} quarters", delta_color="off")

st.divider()
left, right = st.columns([2, 1])

# ---------- chart + log ----------
with left:
    st.subheader("Economic history")
    df = pd.DataFrame(ss.hist).reset_index().rename(columns={"index": "Quarter"})
    df = df.rename(columns={"inf": "Inflation", "une": "Unemployment",
                            "gdp": "GDP Growth", "rate": "Fed Funds Rate"})
    long = df.melt(id_vars="Quarter",
                   value_vars=["Inflation", "Unemployment", "GDP Growth", "Fed Funds Rate"],
                   var_name="Series", value_name="Percent")
    color_scale = alt.Scale(
        domain=["Inflation", "Unemployment", "GDP Growth", "Fed Funds Rate"],
        range=["#ff5f6d", "#38d39f", "#5b8cff", "#ffb84d"])
    line = (alt.Chart(long)
            .mark_line(point=True, strokeWidth=2.3)
            .encode(x=alt.X("Quarter:Q", title="Quarter"),
                    y=alt.Y("Percent:Q", title="Percent"),
                    color=alt.Color("Series:N", scale=color_scale,
                                    legend=alt.Legend(orient="bottom", title=None)),
                    tooltip=["Quarter", "Series", alt.Tooltip("Percent", format=".2f")]))
    target = (alt.Chart(pd.DataFrame({"y": [2.0]}))
              .mark_rule(strokeDash=[4, 4], color="#ff5f6d", opacity=0.35)
              .encode(y="y:Q"))
    st.altair_chart((line + target).properties(height=360), use_container_width=True)

    st.subheader("Policy log")
    st.container(height=180).markdown("\n\n".join(f"- {l}" for l in ss.log))

# ---------- controls ----------
with right:
    st.subheader("Policy toolkit")
    rate = st.slider("Federal funds rate (%)", 0.0, 12.0, float(s["rate"]), 0.25, disabled=fin)
    real = rate - s["expInf"]
    stance = ("Restrictive, cooling demand" if real > P["rNeutral"] + 0.4
              else "Accommodative, stimulating demand" if real < P["rNeutral"] - 0.4
              else "Roughly neutral")
    st.caption(f"Real rate ≈ **{real:.2f}%**. {stance}")

    qe = st.slider("Balance sheet · QT ◄ 0 ► QE", -100, 100, int(s.get("qe", 0)), 10, disabled=fin,
                   help="Quantitative easing (right) adds demand stimulus even when rates are at "
                        "zero; quantitative tightening (left) drains it.")
    guide_label = st.radio("Forward guidance", list(GUIDANCE), index=1, horizontal=True, disabled=fin,
                           help="Credibility of your commitment to 2%. Hawkish guidance re-anchors "
                                "inflation expectations to target faster, so disinflation costs fewer jobs.")

    ev = ss.event
    if not fin:
        if ev["name"] != "Quiet quarter":
            st.warning(f"⚡ **{ev['name']}.** {ev['desc']}")
        else:
            st.info("**Calm waters.** No major shock expected next quarter.")

    sel_col, adv_col = st.columns([1, 1])
    dist = sel_col.selectbox("Advance by", list(DIST), disabled=fin, label_visibility="collapsed")
    if adv_col.button(f"Advance ▶", type="primary", disabled=fin, use_container_width=True):
        advance(rate, float(qe), GUIDANCE[guide_label], DIST[dist]); st.rerun()
    if ss.get("pause_reason") and not fin:
        st.info(f"⏸ {ss.pause_reason}")

    if not fin:
        if st.button("🏁 Finalize term", use_container_width=True, disabled=ss.qtr == 0):
            ss.finalized = True; st.rerun()
    else:
        if st.button("🔄 New game", type="primary", use_container_width=True):
            new_game(); st.rerun()

    st.subheader("Scorecard")
    h = health(s); cr = round(s.get("cred", 100))
    gh, hc = grade_for(h); gc, cc = grade_for(cr)
    sc1, sc2 = st.columns(2)
    sc1.metric("Economic health", f"{h}/100", "dual mandate", delta_color="off")
    sc1.markdown(f"<div style='font-size:34px;font-weight:800;color:{hc};margin-top:-6px'>{gh}</div>",
                 unsafe_allow_html=True)
    sc2.metric("Fed credibility", f"{cr}/100", "policy space & risk", delta_color="off")
    sc2.markdown(f"<div style='font-size:34px;font-weight:800;color:{cc};margin-top:-6px'>{gc}</div>",
                 unsafe_allow_html=True)
    st.caption("Optimize **both**. Easy money flatters the economy while quietly draining the "
               "Fed's credibility. Near-zero rates (no policy space), negative real rates "
               "(asset froth), heavy QE/QT, and un-anchored expectations all erode it.")

# ---------- finalized results ----------
if fin and ss.qtr > 0:
    rows = ss.hist[1:]
    econ_avg = round(sum(health(x) for x in rows) / len(rows))
    cred_avg = round(sum(x.get("cred", 100) for x in rows) / len(rows))
    overall = round((econ_avg + cred_avg) / 2)
    g, col = grade_for(overall)
    ge, _ = grade_for(econ_avg); gc2, _ = grade_for(cred_avg)
    yrs = ss.qtr / 4
    msg = ("A masterclass. A strong economy and a sound, credible Fed." if overall >= 90 else
           "A steady hand across both mandates and institutional health." if overall >= 80 else
           "Serviceable, but you traded off one objective for the other." if overall >= 68 else
           "Markets questioned your credibility." if overall >= 55 else
           "Chaos. The economy or the Fed's standing (or both) came apart.")
    st.divider()
    st.markdown(f"## 🏁 Tenure finalized. Overall grade "
                f"<span style='color:{col}'>{g}</span> ({overall}/100) "
                f"over **{ss.qtr} quarters ({yrs:.1f} years)**", unsafe_allow_html=True)
    f1, f2 = st.columns(2)
    f1.metric("Avg economic health", f"{econ_avg}/100 · {ge}")
    f2.metric("Avg Fed credibility", f"{cred_avg}/100 · {gc2}")
    st.write(msg)
