"""2026-27 activities for the Aspen Institute Unlocking Opportunity work and related program changes, added at
F. Mixson's request on 12/3/2026. Sources: Aspen Work Group agenda (Oct 20, 2026) quoting the April 27, 2026 goals,
and the Aspen meeting notes in Frank's Downloads folder.

Saved as activities added directly (manual_activities). Running this again adds nothing that is already there.

    python -m tools.aspen_b1_activities
"""
from sff import data as D

BY = "Aspen project files (requested by F. Mixson 12/3/2026)"
AA = "Academic Affairs"

ACTIVITIES = [
    {"fiscal_year": "FY27", "area": AA, "division": "Academic Affairs", "strategy": "B.1", "secondary": "C.3",
     "activity": "Use the Aspen Institute Unlocking Opportunity initiative to identify high-value programs, using "
                 "local wages and transfer outcomes, and move students into them.",
     "cost": None, "funding_source": "Other",
     "note": "Goals (April 27, 2026, as quoted in the Oct 20, 2026 work group agenda): by fall 2028, add 800 students "
             "to high-value programs (450 in high-value transfer programs/ADTs and 350 in high-value workforce "
             "programs); move about 500 students out of low-value transfer pathways and 1,130 out of undecided; raise "
             "the transfer rate from 31% to 45%. Team attended the Unlocking Opportunity Collaborative in Irving, "
             "Oct 26-28, 2026 (Onboarding & Advising, Workforce, Bachelor's Attainment and Pre-Health tracks); "
             "Aspen site visit planned for spring 2027. Transfer goal revision (+450, +700 or +950) under discussion."},
    {"fiscal_year": "FY27", "area": AA, "division": "Health Occupation", "strategy": "B.1", "secondary": "C.1",
     "activity": "Develop a Health Science AA so pre-health students have a clear path into high-value health care "
                 "programs and careers.",
     "cost": None, "funding_source": "No additional cost",
     "note": "Part of the Aspen Unlocking Opportunity pre-health strategy (create or expand high-value health care "
             "programs and advise pre-health students onto high-value workforce and transfer tracks)."},
    {"fiscal_year": "FY27", "area": AA, "division": "Academic Affairs", "strategy": "C.3", "secondary": "B.1",
     "activity": "Build 2+2 transfer maps with four-year partners, starting with a CSULB summit, so students transfer "
                 "with junior standing in their major.",
     "cost": None, "funding_source": "No additional cost",
     "note": "Aspen meeting notes: summit with CSULB to develop 2+2 maps; program mapping round 2 under way in most "
             "divisions; open question of how to build out four-year maps. The Oct 20, 2026 agenda names the 2+2 maps "
             "and the CSU application campaign as the evidence for raising the high-value transfer goal."},
    {"fiscal_year": "FY27", "area": AA, "division": "Academic Affairs", "strategy": "B.1", "secondary": "A.5",
     "activity": "Reduce the number of undecided students by helping them choose a high-value program and an "
                 "education plan in their first year.",
     "cost": None, "funding_source": "No additional cost",
     "note": "Aspen goal (April 27, 2026): move about 1,130 students out of undecided by fall 2028. Aspen meeting "
             "notes: encourage the \"Light Your Fire\" class within the first-year education plan."},
]


def run() -> int:
    have = set(D.load_manual_activities()["activity"].str.strip().str.lower())
    new = [r for r in ACTIVITIES if r["activity"].strip().lower() not in have]
    if new:
        D.add_manual_activities(new, BY)
    return len(new)


if __name__ == "__main__":
    n = run()
    print(f"Added {n} Aspen-related 2026-27 activities ({len(ACTIVITIES) - n} were already there).")
