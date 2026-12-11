from datetime import date
from pathlib import Path

from agent.candidate_metadata import CandidateMetadata
from agent.cv_reader import extract_pdf_text
from agent.metadata_extractor import extract_candidate_metadata


data_dir = Path(__file__).resolve().parent / "data"
expected = {
    "cv_ada.pdf": (
        "Ada", "Lovelace", None, None, None,
        "Undergraduate Teaching Assistant - Grading Lead", {"python", "pandas"},
    ),
    "cv_alan.pdf": (
        "Alan", "Turing", "https://linkedin.com/altur", 2.1667, "Chapel Hill",
        "Graduate Research Assistant", {"python", "pandas", "c++"},
    ),
    "resume_hedy.pdf": (
        "Hedy", "Lamarr", "https://linkedin.com/in/hedylamarr111", 2.3333, "New York City",
        "Data Engineer", {"python", "apache beam", "hadoop", "spark"},
    ),
}

for filename, (*expected_fields, expected_skills) in expected.items():
    cv_text = extract_pdf_text(data_dir / filename)
    candidate = extract_candidate_metadata(cv_text, as_of=date(2026, 11, 25))

    actual_fields = [
        candidate.name, candidate.surname, candidate.linkedin_url,
        candidate.years_of_experience, candidate.location, candidate.candidate_role,
    ]
    assert actual_fields == expected_fields, f"{filename}: {actual_fields!r}"

    skill_keys = {skill.casefold() for skill in candidate.technologies}
    missing = expected_skills - skill_keys
    assert not missing, f"{filename}: missing technologies {sorted(missing)}"
    print(f"PASS: {filename} - all seven fields checked")

assert extract_candidate_metadata("   ") == CandidateMetadata()
print("PASS: Empty text produces an empty candidate record")