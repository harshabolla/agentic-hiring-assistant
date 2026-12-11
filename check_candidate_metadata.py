from pathlib import Path

from agent.cv_reader import extract_pdf_text
from agent.metadata_extractor import extract_candidate_metadata


DATA_DIR = Path(__file__).resolve().parent / "data"

expected_headers = {
    "cv_ada.pdf": ("Ada", "Lovelace", False),
    "cv_alan.pdf": ("Alan", "Turing", True),
    "resume_hedy.pdf": ("Hedy", "Lamarr", True),
}

expected_technologies = {
    "cv_ada.pdf": {"python", "pandas"},
    "cv_alan.pdf": {"python", "pandas"},
    "resume_hedy.pdf": {"python", "apache beam", "hadoop", "spark"},
}

for filename, expected_header in expected_headers.items():
    cv_text = extract_pdf_text(DATA_DIR / filename)
    candidate = extract_candidate_metadata(cv_text)

    actual_header = (
        candidate.name,
        candidate.surname,
        bool(candidate.linkedin_url),
    )
    assert actual_header == expected_header, (
        f"{filename}: expected {expected_header}, got {actual_header}"
    )

    skill_keys = {skill.casefold() for skill in candidate.technologies}
    missing = expected_technologies[filename] - skill_keys
    assert not missing, f"{filename}: missing technologies {sorted(missing)}"

    print(
        f"PASS: {filename} - {candidate.name} {candidate.surname}, "
        f"LinkedIn found: {actual_header[2]}, {len(skill_keys)} technologies"
    )