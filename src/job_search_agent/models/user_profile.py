"""User profile model for job matching."""

from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class TargetRoleLevel(str, Enum):
    """Target job levels for the user."""

    NEW_GRAD = "new_grad"
    L3 = "l3"
    ENTRY = "entry"
    JUNIOR = "junior"


class Education(BaseModel):
    """Education entry."""

    school: str
    degree: str
    field: str
    graduation_date: str
    gpa: Optional[float] = None


class Experience(BaseModel):
    """Work experience entry."""

    company: str
    role: str
    duration: str
    location: Optional[str] = None
    highlights: list[str] = Field(default_factory=list)


class UserProfile(BaseModel):
    """User's professional profile for job matching."""

    name: str
    email: Optional[str] = None
    phone: Optional[str] = None
    location: str = Field(description="Current location, e.g., 'Brooklyn, NY'")
    target_locations: list[str] = Field(default=["United States"])

    # Education
    education: list[Education] = Field(description="List of education entries")
    graduation_date: str = Field(description="Expected graduation, e.g., 'May 2026'")
    degree_level: str = Field(default="Master's")

    # Skills
    primary_skills: list[str] = Field(
        description="Core skills like Python, PyTorch, TensorFlow"
    )
    secondary_skills: list[str] = Field(
        default_factory=list, description="Supporting skills like Docker, FastAPI"
    )

    # Experience
    experience: list[Experience] = Field(
        default_factory=list, description="Work experience entries"
    )

    # Target roles
    target_roles: list[str] = Field(
        default=["AI Engineer", "ML Engineer", "Software Engineer"]
    )
    target_levels: list[TargetRoleLevel] = Field(
        default=[TargetRoleLevel.NEW_GRAD, TargetRoleLevel.L3]
    )

    # LinkedIn
    linkedin_url: Optional[str] = None
    github_url: Optional[str] = None

    @property
    def all_skills(self) -> list[str]:
        """Get all skills combined."""
        return self.primary_skills + self.secondary_skills

    @property
    def current_school(self) -> str:
        """Get the most recent school."""
        if self.education:
            return self.education[0].school
        return "Unknown"

    def get_skill_keywords(self) -> set[str]:
        """Get lowercase skill keywords for matching."""
        return {skill.lower() for skill in self.all_skills}
