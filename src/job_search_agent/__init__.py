"""Job Search Agent - Multi-agent job search system using OpenAI Agents SDK."""

__version__ = "0.1.0"

from .agents import run_job_search, JobSearchManager
from .models import UserProfile, JobListing, JobSearchResult
from .scheduler import JobSearchScheduler, run_scheduler
from .output import format_job_report, OutputFormat

__all__ = [
    "run_job_search",
    "JobSearchManager",
    "UserProfile",
    "JobListing",
    "JobSearchResult",
    "JobSearchScheduler",
    "run_scheduler",
    "format_job_report",
    "OutputFormat",
]
