import re
from datetime import date, datetime
from typing import NamedTuple

from agent.candidate_metadata import CandidateMetadata


LINKEDIN_PATTERN = re.compile(
    r"\b(?:https?://)?(?:www\.)?linkedin\.com/(?:in/)?[a-z0-9_%.-]+",
    re.IGNORECASE,
)
MONTH_YEAR = r"[A-Za-z]{3,9}\.?\s+\d{4}"
WORK_PERIOD = re.compile(
    rf"\b({MONTH_YEAR})\s*[-–—]\s*({MONTH_YEAR}|present)\b",
    re.IGNORECASE,
)
ROLE_WORD = re.compile(
    r"\b(?:engineer|engineering|assistant|intern|scientist|analyst|developer|manager)\b",
    re.IGNORECASE,
)
INTERNSHIP_ROLE = re.compile(r"\bintern(?:ship)?\b", re.IGNORECASE)
ACADEMIC_ROLE = re.compile(r"\b(?:teaching|research) assistant\b", re.IGNORECASE)

SKILL_SECTIONS = {"technical skills", "skills"}
SKILL_LABELS = {
    "languages", "tools and frameworks", "frameworks/libraries", "tools", "technologies",
}
WORK_SECTIONS = {
    "experience", "relevant experience", "industry experience",
    "research experience", "work experience", "professional experience",
}
OTHER_SECTIONS = {"education", "projects", "leadership experience"}


class WorkEntry(NamedTuple):
    start: date
    end_text: str
    role: str


def _month_start(value: str) -> date:
    month, year = value.replace(".", "").split()
    return datetime.strptime(f"{month[:3].title()} {year}", "%b %Y").date()


def _month_index(value: date) -> int:
    return value.year * 12 + value.month - 1


def _extract_work_entries(lines: list[str]) -> list[WorkEntry]:
    entries: list[WorkEntry] = []
    in_work = False

    for index, line in enumerate(lines):
        heading = line.casefold()
        if heading in WORK_SECTIONS:
            in_work = True
        elif heading in SKILL_SECTIONS or heading in OTHER_SECTIONS:
            in_work = False

        period = WORK_PERIOD.search(line) if in_work else None
        if not period:
            continue

        role = line[:period.start()].strip(" |")
        if not ROLE_WORD.search(role):
            role = lines[index + 1] if index + 1 < len(lines) else ""
        if not ROLE_WORD.search(role):
            continue

        try:
            start = _month_start(period.group(1))
        except ValueError:
            continue

        entries.append(WorkEntry(start, period.group(2), role))

    return entries


def _professional_years(entries: list[WorkEntry], as_of: date) -> float | None:
    qualifying_months: set[int] = set()
    needs_verification = not entries
    current_month = _month_index(as_of)

    for entry in entries:
        if INTERNSHIP_ROLE.search(entry.role):
            continue
        if ACADEMIC_ROLE.search(entry.role):
            needs_verification = True
            continue

        try:
            end = as_of if entry.end_text.casefold() == "present" else _month_start(entry.end_text)
        except ValueError:
            needs_verification = True
            continue

        start_month = _month_index(entry.start)
        end_month = _month_index(end)
        if end_month < start_month:
            needs_verification = True
            continue

        qualifying_months.update(range(start_month, min(end_month, current_month) + 1))

    if not qualifying_months and needs_verification:
        return None
    return round(len(qualifying_months) / 12, 4)


def _extract_location(lines: list[str]) -> str | None:
    if len(lines) < 2:
        return None

    fields = re.split(r"[|•]", lines[1])
    if len(fields) < 2:
        return None

    location = fields[-1].strip(" []")
    if location.casefold() in {"linkedin", "github", "portfolio"}:
        return None

    return location if re.fullmatch(r"[A-Za-z][A-Za-z .,'-]+", location) else None


def _extract_technologies(lines: list[str]) -> list[str]:
    technologies: dict[str, str] = {}
    in_skills = False

    for line in lines:
        heading = line.casefold()
        if heading in SKILL_SECTIONS:
            in_skills = True
            continue
        if not in_skills:
            continue
        if heading in WORK_SECTIONS or heading in OTHER_SECTIONS:
            break

        label, separator, values = line.partition(":")
        label = label.split("(", maxsplit=1)[0].strip().casefold()
        if not separator or label not in SKILL_LABELS:
            continue

        for item in re.split(r"[,()/]", values):
            skill = item.strip()
            if skill:
                technologies.setdefault(skill.casefold(), skill)

    return list(technologies.values())


def extract_candidate_metadata(
    cv_text: str, *, as_of: date | None = None
) -> CandidateMetadata:
    """Extract all seven metadata fields from one CV text."""
    clean_text = cv_text.replace("\u200b", "")
    lines = [line.strip() for line in clean_text.splitlines() if line.strip()]
    if not lines:
        return CandidateMetadata()

    name_parts = lines[0].split(maxsplit=1)
    match = LINKEDIN_PATTERN.search("\n".join(lines[:8]))
    linkedin_url = match.group().rstrip(".") if match else None
    if linkedin_url and not linkedin_url.lower().startswith(("http://", "https://")):
        linkedin_url = f"https://{linkedin_url}"

    work_entries = _extract_work_entries(lines)
    latest_entry = max(work_entries, key=lambda entry: entry.start, default=None)

    return CandidateMetadata(
        surname=name_parts[1] if len(name_parts) == 2 else None,
        name=name_parts[0],
        linkedin_url=linkedin_url,
        years_of_experience=_professional_years(work_entries, as_of or date.today()),
        technologies=_extract_technologies(lines),
        location=_extract_location(lines),
        candidate_role=latest_entry.role if latest_entry else None,
    )