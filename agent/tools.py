from typing import List

from langchain_core.tools import tool

# Added @tool so ToolNode can register and dispatch lookup_market_salary;
# without it, model tool calls to this function failed at runtime.
@tool
def lookup_market_salary(role: str, location: str) -> dict:
    """Look up salary benchmarks for a given role and location.

    Args:
        role: The job title.
        location: The city or region.

    Returns:
        A dict with min, max, and median annual gross salary in EUR.
    """
    salary_db = {
        ("data scientist", "new york city"): {"min": 60000, "max": 150000, "median": 75000, "currency": "EUR"},
        ("data scientist", "north carolina"): {"min": 65000, "max": 100000, "median": 82000, "currency": "EUR"},
        ("data scientist", "los angeles"): {"min": 55000, "max": 90000, "median": 70000, "currency": "EUR"},
    }
    key = (role.lower().strip(), location.lower().strip())
    return salary_db.get(
        key,
        {
            "min": 50000,
            "max": 90000,
            "median": 68000,
            "currency": "EUR",
            "note": "Estimate. No exact data for this role/location combination.",
        },
    )

@tool
def score_candidate(candidate_skills: list[str], required_skills: list[str]) -> dict:
    """Calculate the percentage of unique job requirements matched by the candidate.

    Args:
        candidate_skills: Skills documented for the candidate.
        required_skills: Skills required by the job.

    Returns:
        The percentage score and lists of matched and missing required skills.
    """
    candidate_skill_keys = {skill.strip().casefold() for skill in candidate_skills}
    candidate_skill_keys.discard("")

    required_by_key: dict[str, str] = {}
    for skill in required_skills:
        label = skill.strip()
        if label:
            required_by_key.setdefault(label.casefold(), label)

    matched_skills = []
    missing_skills = []

    for key, label in required_by_key.items():
        if key in candidate_skill_keys:
            matched_skills.append(label)
        else:
            missing_skills.append(label)

    score = None
    if required_by_key:
        score = round(100 * len(matched_skills) / len(required_by_key), 2)

    return {
        "score": score,
        "matched_skills": matched_skills,
        "missing_skills": missing_skills,
    }
