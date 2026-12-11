from agent.tools import score_candidate

result = score_candidate.invoke({
    "candidate_skills": [" python ", "PANDAS", "Python", "JavaScript"],
    "required_skills": ["Python", "pandas", "Data Engineering", "Java", " PYTHON "],
})

assert result["score"] == 50.0, result
assert result["matched_skills"] == ["Python", "pandas"], result
assert result["missing_skills"] == ["Data Engineering", "Java"], result

empty = score_candidate.invoke({
    "candidate_skills": ["Python"],
    "required_skills": ["", " "],
})

assert empty["score"] is None, empty
assert empty["matched_skills"] == [], empty
assert empty["missing_skills"] == [], empty

print("PASS: Skill matching, duplicates, and empty requirements.")