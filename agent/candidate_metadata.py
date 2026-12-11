from pydantic import BaseModel, Field


class CandidateMetadata(BaseModel):
    """Structured candidate data extracted from a CV."""

    name: str | None = None
    surname: str | None = None
    linkedin_url: str | None = None
    years_of_experience: float | None = Field(default=None, ge=0)
    technologies: list[str] = Field(default_factory=list)
    location: str | None = None
    candidate_role: str | None = None