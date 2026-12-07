"""2025-28 Student Equity Plan strategies for the 2026-27 implementation cycle, as FY27 activities.

Source: "Student Equity Plan Strategy Refresher, 2026-27 implementation cycle" (Student_Equity_Goal_Summary_Sheets.pdf,
ACE Committee site, Meetings/2026/09 September), which summarizes the agreed strategies of the board-approved
2025-28 Student Equity Plan (Board of Trustees 11/5/2025, item 6.01). Added at Frank Mixson's request, 12/7/2026.

Each strategy becomes one activity: SFF strategy code, the unit that leads it, and the named lead(s) as owner.
"Falcon's Finest recognition at 15, 30 and 45 units" is already on the dashboard (manual#3, Falcon pins), so it gets
a note instead of a new row.  Run:  python -m tools.equity_plan_activities [--dry-run]
"""
import sys
import pandas as pd

SRC = "Student Equity Plan 2025-28 (ACE)"
BY = "Student Equity Plan 2025-28, 2026-27 strategies (added 12/7/2026)"
SS, AA = "Student Services", "Academic Affairs"

# (equity goal, area, division, SFF strategy, secondary, activity, lead)
E = [
 ("Equitable Access", SS, "Enrollment Services", "A.2", "A.5",
  "Bring onboarding to partner high schools: expand the College Bound Buccaneers model and deliver key onboarding steps on site.", "Yvette Tafoya"),
 ("Equitable Access", AA, "Educational Partnerships and Programs", "A.3", None,
  "Use dual enrollment as an on-ramp: invite first-generation and credit-recovery students into college-level math or English and launch a universal dual enrollment success course.",
  "Graciela Vasquez; Sasha Leonardo; Stefany Diaz Espana"),
 ("Equitable Access", SS, "Student Equity and Success", "B.5", None,
  "Build early peer connection: create first-year peer groups in Ready Campus by Learning and Career Pathway, with mentoring and resource sharing.", "Lui Amador"),
 ("Equitable Access", SS, "Counseling Services", "A.6", None,
  "Increase FAFSA completion with targeted campaigns and LCP-level data on students who have not applied for financial aid.", "Jamie Quiroz"),
 ("Equitable Access", AA, "Academic Affairs", "A.6", None,
  "Make zero-cost textbook sections visible, searchable and filterable in student planning tools.", "Colleen McKinley"),
 ("Equitable Access", SS, "Enrollment Services", "A.4", None,
  "Remove the summer/fall reapplication barrier so students can move between summer and fall entry without a second application.", "Yvette Tafoya"),
 ("Completion", SS, "Counseling Services", "B.3", "A.5",
  "Increase first-term completion of comprehensive student education plans so every student has an actionable academic roadmap.", "Jamie Quiroz"),
 ("Completion", AA, "Academic Affairs", "B.2", None,
  "Coordinate schedules around student pathways: reduce conflicts among major and GE courses and use Degree Mapper demand to build the schedule.", "Colleen McKinley; Jamie Quiroz"),
 ("Completion", AA, "Academic Affairs", "B.2", "B.5",
  "Give academic areas progress and degree-audit data for student-centered scheduling and timely intervention.", "Colleen McKinley"),
 ("Completion", SS, "Enrollment Services", "B.2", None,
  "Identify and serve near-completers: track students approaching completion, identify remaining courses and offer them in workable formats.", "Yvette Tafoya"),
 ("Completion", AA, "Academic Success (Library Sciences)", "B.4", None,
  "Expand tutoring in identified high-enrollment courses where stronger success can improve momentum and reduce equity gaps.", "Shawna Baskette"),
 ("Completion", AA, "Academic Affairs", "B.5", None,
  "Promote Canvas templates for more consistent course delivery and student navigation.", "Colleen McKinley"),
 ("Persistence", "President's Office", "Office of Public Relations and Communication", "B.5", None,
  "Reach students before and after stop-out with coordinated text, email and phone outreach to those who do not re-enroll, with follow-up in later terms.",
  "Chelsea Van Doornum; Student Services deans"),
 ("Persistence", SS, "Counseling Services", "B.5", None,
  "Connect classmates through Study Buddy in Navigate Student so students in the same section can form study groups.", "Jamie Quiroz"),
 ("Persistence", SS, "Counseling Services", "B.5", None,
  "Intervene early with students on academic probation: early workshops, personalized guidance and direct connections to support.", "Jamie Quiroz"),
 ("Persistence", SS, "Student Affairs", "B.6", None,
  "Use FalConnect milestone badges tied to student-success milestones to reinforce motivation and belonging.", "Elizabeth Miller"),
 ("Persistence", SS, "Student Services", "B.5", None,
  "Learn why students withdraw: drop surveys and outreach at 15-, 30- and 45-unit milestones to understand barriers and re-engage students.",
  "Robyn Brammer; Yvette Tafoya"),
 ("Math & English Completion", AA, "Science, Engineering, and Mathematics", "B.4", None,
  "Open matching math and English sections when waitlists close, keeping the needed modality and time of day when possible.", "Michael Page; Sunny Rothstein"),
 ("Math & English Completion", AA, "Science, Engineering, and Mathematics", "B.4", "C.2",
  "Re-engage students who withdraw from math or English with motivational outreach and confidence-building support (also listed under the Transfer goal as transfer preparation).",
  "Michael Page; Sunny Rothstein"),
 ("Math & English Completion", SS, "Counseling Services", "B.3", "C.3",
  "Show the preferred math course for each major in Degree Planner and the automated education plan, so students choose the math that fits their major and transfer goal.",
  "Jamie Quiroz"),
 ("Math & English Completion", AA, "Academic Success (Library Sciences)", "B.4", None,
  "Prioritize tutoring for Math 112, English 100, English 103 and other identified high-enrollment courses.", "Shawna Baskette"),
 ("Math & English Completion", AA, "Academic Affairs", "B.4", None,
  "Share timely course and degree-progress data so math and English support can start before students fall too far behind.", "Colleen McKinley"),
 ("Transfer", SS, "Counseling Services", "C.2", "C.3",
  "Create transfer cohorts early: recruit disproportionately impacted students into transfer-focused cohorts tied to 15- and 30-unit milestones.", "Jamie Quiroz"),
 ("Transfer", SS, "Counseling Services", "C.3", None,
  "Focus on the top local transfer destinations with more tours, campus connections, marketing and school-specific cohorts.", "Nelly Alvarado"),
]
MATCH = {  # strategy already on the dashboard -> note on that activity
 "manual#3": "Also a 2025-28 Student Equity Plan strategy (Persistence goal, 2026-27 cycle): Falcon's Finest recognition "
             "at 15, 30 and 45 units to celebrate progress and encourage the next registration step. Lead: Chelsea Van Doornum.",
}

if __name__ == "__main__":
    from sff import data as D
    recs = [dict(fiscal_year="FY27", area=a, division=d, department=None, strategy=s, secondary=s2, activity=t,
                 funding_source=SRC, cost=None, owner=lead, note=f"Student Equity Plan 2025-28 goal: {g}")
            for g, a, d, s, s2, t, lead in E]
    valid = set(D.strategies(D.load_matrix())["code"])
    bad = [(r["activity"][:40], e) for r in recs if (e := D.validate_manual(r, valid))]
    assert not bad, bad
    print(f"{len(recs)} activities to add; {len(MATCH)} note(s) on existing activities")
    if "--dry-run" not in sys.argv:
        D.add_manual_activities(recs, BY)
        st = D.load_activity_status()
        last = st.sort_values("timestamp").groupby("activity_key").tail(1).set_index("activity_key")
        rows = []
        for key, note in MATCH.items():
            c = last.loc[key] if key in last.index else None
            prev = c["outcome"] if c is not None and isinstance(c["outcome"], str) else ""
            rows.append({"activity_key": key, "status": c["status"] if c is not None else "Not started",
                         "outcome": (prev + " " + note).strip(),
                         "expected_result": c["expected_result"] if c is not None else None,
                         "result_rating": c["result_rating"] if c is not None else None})
        D.append_activity_status(pd.DataFrame(rows), BY)
        print("saved")
