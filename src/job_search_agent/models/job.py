"""Job listing and related models."""

from datetime import datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field, computed_field


class JobSource(str, Enum):
    """Source of the job listing."""

    LINKEDIN_JOBS = "linkedin_jobs"
    LINKEDIN_POST = "linkedin_post"


class RecruiterStatus(str, Enum):
    """Recruiter activity status."""

    ACTIVELY_RECRUITING = "actively_recruiting"
    RECENTLY_ACTIVE = "recently_active"
    INACTIVE = "inactive"
    UNKNOWN = "unknown"


class Recruiter(BaseModel):
    """Recruiter information extracted from LinkedIn."""

    name: str
    profile_url: str
    title: Optional[str] = None
    company: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    status: RecruiterStatus = RecruiterStatus.UNKNOWN
    last_activity_date: Optional[datetime] = None
    connection_degree: Optional[int] = Field(
        default=None, description="1st, 2nd, or 3rd degree connection"
    )


class CompanyConnection(BaseModel):
    """A connection working at the target company."""

    name: str
    profile_url: str
    title: str
    connection_degree: int = Field(description="1st, 2nd, or 3rd degree")


class CompanyInfo(BaseModel):
    """Company information."""

    name: str
    linkedin_url: Optional[str] = None
    website: Optional[str] = None
    industry: Optional[str] = None
    size: Optional[str] = None
    headquarters: Optional[str] = None


class JobListing(BaseModel):
    """Complete job listing with all metadata."""

    # Core job info
    job_id: str
    title: str
    company_name: str
    company_info: Optional[CompanyInfo] = None
    location: str
    job_url: str
    source: JobSource

    # Posting metadata
    posted_date: datetime
    post_age_days: int = Field(description="Days since posting")

    # Engagement metrics (for posts)
    num_applicants: Optional[int] = None
    num_comments: int = Field(default=0, description="Number of comments on the post")
    num_reactions: int = Field(default=0, description="Number of reactions on the post")

    # Recruiter info
    recruiter: Optional[Recruiter] = None

    # Company connections (potential referrals)
    connections_at_company: list[CompanyConnection] = Field(default_factory=list)

    # Scoring
    relevance_score: float = Field(
        default=0.0, ge=0.0, le=1.0, description="Job-profile relevance (0-1)"
    )
    priority_score: float = Field(
        default=0.0, description="Composite priority score for ranking"
    )

    # Job details
    description: Optional[str] = None
    requirements: list[str] = Field(default_factory=list)
    required_skills: list[str] = Field(default_factory=list)

    @computed_field
    @property
    def competition_level(self) -> str:
        """Estimate competition based on comments/applicants."""
        if self.num_applicants and self.num_applicants > 100:
            return "high"
        if self.num_comments > 50:
            return "high"
        if self.num_comments > 20:
            return "medium"
        return "low"

    @computed_field
    @property
    def has_referral_opportunity(self) -> bool:
        """Check if there are connections for potential referral."""
        return len(self.connections_at_company) > 0


class JobSearchResult(BaseModel):
    """Final output containing all processed jobs."""

    generated_at: datetime = Field(default_factory=datetime.now)
    total_jobs_found: int
    total_jobs_after_filtering: int
    user_profile_summary: str
    search_criteria: dict = Field(default_factory=dict)
    jobs: list[JobListing]

    @computed_field
    @property
    def high_priority_count(self) -> int:
        """Count jobs with priority score > 100."""
        return sum(1 for job in self.jobs if job.priority_score > 100)

    @computed_field
    @property
    def with_referral_count(self) -> int:
        """Count jobs with potential referral connections."""
        return sum(1 for job in self.jobs if job.has_referral_opportunity)
