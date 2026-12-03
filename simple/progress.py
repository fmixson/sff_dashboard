"""Page 1: completers and the measures that lead to completion, in plain language."""
from datetime import date

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from sff import config as C, data as D
from simple import theme as T
from views import common

BLUE, INK, MUTED = T.NAVY, T.INK, T.GRAY

res, is_sample = common.kpi_results()
if is_sample:
    common.sample_banner()

import re

as_of_m = re.search(r"(\d{4})-(\d{2})-(\d{2})", D.kpi_source() or "")
AS_OF = date(*map(int, as_of_m.groups())) if as_of_m else date.today()
cohorts = sorted(res.loc[res["kpi_code"] == "CMP-TD", "year"].unique())

# ---------------------------------------------------------------- top of the page: group buttons, then the cards
from sff import charts

T.banner("Students First Framework – Progress Overview",
         "Cerritos College · Goal: 50% of students complete within five years by spring 2029")

if not cohorts or "CMP-U60" not in set(res["kpi_code"]):
    st.info("Completion results are not loaded yet. Run `python -m tools.build_db`, then restart this page.")
    st.stop()


def cohort_label(y):
    """Started Fall 2024 (2029 grads): the spring they reach five years."""
    return f"Started Fall {y[:4]} ({int(y[:4]) + 5} grads)"


cohort = st.segmented_control(
    "Which group of students?", cohorts, format_func=cohort_label, key="cohort",
    default=D.GOAL_COHORT if D.GOAL_COHORT in cohorts else cohorts[-1],
    help="Each group is the first-time students who started at Cerritos College that fall. "
         "The cards, the goal bar and everything below follow this choice.") or D.GOAL_COHORT
fall = cohort[:4]
goal_pct = C.GOAL_TARGET * 100


def overview_top(cohort: str):
    """The Cohort KPI Dashboard's two rows of cards and the goal bar, for the chosen group."""
    gf = int(cohort[:4])
    pick = lambda code: res[(res["kpi_code"] == code) & (res["group"] == "All students") & (res["year"] == cohort)]
    t, enr, u45 = pick("CMP-TD"), pick("ENR-NOW"), pick("U45")
    if t.empty:
        st.info(f"No completion results yet for students who started in Fall {gf}.")
        return
    num = lambda code: (int(pick(code)["numerator"].iloc[0]) if not pick(code).empty else None)
    who = f"Fall {gf} cohort"
    n_, N_, v_ = int(t["numerator"].iloc[0]), int(t["denominator"].iloc[0]), float(t["value"].iloc[0])
    # Row 1 (same cards as the Cohort KPI Dashboard): completion to date, then how the completers got there.
    # The three groups don't overlap, so they add up to the completion card.
    c1, c2, c3, c4 = st.columns(4)
    c1.markdown(T.tile("5-year completion to date", f"{v_:.1%}", f"{n_:,} of {N_:,} · {who}",
                       T.RED if v_ < C.GOAL_BASELINE else T.NAVY,
                       f"Students who started in Fall {gf} and have already earned a degree, a certificate or a GE "
                       f"pattern certification, or completed 60+ degree-applicable units. It keeps rising until "
                       f"spring {gf + 5}."),
                unsafe_allow_html=True)
    cert = sum(x for x in (num("CMP-CERT"), num("CMP-GE")) if x is not None)
    for col, v, label, tip in [
        (c2, cert, "Earned a certificate (no degree)",
         "Earned a certificate or a GE pattern certification (CSU GE, IGETC or Cal-GETC) but no degree so far. "
         "Students with a degree are counted under degrees."),
        (c3, num("CMP-DEG"), "Earned a degree", "Earned an associate degree so far, with or without a certificate."),
        (c4, num("CMP-U60"), "60+ units (no award yet)",
         "Completed 60 or more degree-applicable units but has not yet earned a degree, certificate or GE pattern "
         "certification."),
    ]:
        if v is not None:
            col.markdown(T.tile(label, f"{v / N_:.1%}", f"{v:,} of {N_:,} · {who}", T.NAVY, tip),
                         unsafe_allow_html=True)
    # Row 2: what it takes to reach the goal, and the students still on the way.
    d1, d2, d3 = st.columns(3)
    d1.markdown(T.tile(f"More completers needed for {C.GOAL_TARGET:.0%}", f"{max(0, round(C.GOAL_TARGET * N_) - n_):,}",
                       f"by spring {gf + 5}"), unsafe_allow_html=True)
    if not enr.empty:
        d2.markdown(T.tile("Active this year", f"{int(enr['numerator'].iloc[0]):,}",
                           f"{enr['value'].iloc[0]:.0%} of the {who}", T.NAVY,
                           "Attempted degree-applicable units this academic year (summer and fall onward). The "
                           "student-level file has no current-term enrollment flag, so this counts students with new "
                           "units attempted this year."), unsafe_allow_html=True)
    if not u45.empty:
        d3.markdown(T.tile("Completed 45+ units", f"{int(u45['numerator'].iloc[0]):,}",
                           f"{u45['value'].iloc[0]:.0%} of the {who}", T.NAVY,
                           "Completed 45 or more degree-applicable units so far, including those who have completed."),
                    unsafe_allow_html=True)
    st.write("")
    fig0 = charts.goal_progress(C.GOAL_BASELINE, C.GOAL_TARGET, v_, f"{who}, to date")
    fig0.data[-1].marker.color = T.NAVY                     # match the KPI dashboard's navy
    for an in fig0.layout.annotations:
        if an.font and an.font.color == "#2a78d6":
            an.font.color = T.NAVY
    st.plotly_chart(fig0, width="stretch", config={"displayModeBar": False})
    yrs_in = (AS_OF - date(gf, 8, 15)).days / 365.25
    stage = ("in their first term" if yrs_in < 0.5 else
             f"about {round(yrs_in)} year{'s' if round(yrs_in) != 1 else ''} into their five years")
    st.caption(f"The 29% baseline and 50% goal are five-year rates. As of {AS_OF:%B} {AS_OF.day}, {AS_OF.year} the "
               f"Fall {gf} students are {stage}; their rate counts every completer so far and will keep rising until "
               f"spring {gf + 5}.")


overview_top(cohort)

# ---------------------------------------------------------------- by student group
T.band("Completion by student group")
st.caption(f"Share of each group's Fall {fall} students who have completed so far. The goal is {goal_pct:.0f}% for every group.")
g = res[(res["kpi_code"] == "CMP-TD") & (res["year"] == cohort) & (res["group"] != "All students")].copy()
g = g[pd.to_numeric(g["denominator"], errors="coerce") >= 30].sort_values("value")     # small groups swing too much
fig = go.Figure(go.Bar(
    x=g["value"], y=g["group"].replace({"Unknown": "Not reported"}), orientation="h", marker_color=BLUE, marker_line_width=0,
    text=[f"{x:.0%}" for x in g["value"]], textposition="outside", cliponaxis=False,
    customdata=g[["numerator", "denominator"]].astype(int).values,
    hovertemplate="%{y}: %{x:.1%} (%{customdata[0]:,} of %{customdata[1]:,} students)<extra></extra>"))
fig.add_vline(x=C.GOAL_TARGET, line_dash="dash", line_color=T.RED, line_width=2,
              annotation_text=f"Goal {goal_pct:.0f}%", annotation_position="top")
fig.update_layout(height=60 + 46 * len(g), margin=dict(l=10, r=40, t=30, b=30), bargap=0.35,
                  xaxis=dict(range=[0, 0.6], tickformat=".0%", showgrid=False, zeroline=False),
                  yaxis=dict(showgrid=False), plot_bgcolor="rgba(0,0,0,0)", showlegend=False)
st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
st.caption("Groups with fewer than 30 students are left off because their rates swing widely from year to year.")

# KPI cards and the all-groups table were removed 12/3/2026 at F. Mixson's request; the lever KPIs are on
# "What we're doing about it" (one tab per lever).

st.divider()
st.caption(f"Source: IERPG student cohort report ({D.kpi_source().split('(')[-1].rstrip(')') or 'latest'}). "
           f"\"Students\" are first-time students who started in the fall. Counts only; no student records are shown. "
           "More detail is in the full SFF dashboard.")
