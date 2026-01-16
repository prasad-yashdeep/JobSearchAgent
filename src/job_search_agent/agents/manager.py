"""Job Search Manager - Orchestrates the multi-agent job search workflow."""

import json
from datetime import datetime
from typing import Any

from agents import Agent, Runner

from ..models.user_profile import UserProfile
from ..models.job import JobSearchResult, JobListing, JobSource
from ..mcp.linkedin_server import create_linkedin_mcp_server
from .discovery import create_discovery_agent
from .enricher import create_enricher_agent
from .ranker import create_ranker_agent

MANAGER_INSTRUCTIONS = """
You are the Job Search Manager, orchestrating a multi-agent system to find and prioritize job opportunities.

## Your Role
Coordinate specialized agents to discover, enrich, and rank job opportunities matching the user's profile.

## User Profile
Name: {name}
Education: {degree_level} at {school}, graduating {graduation_date}
Skills: {skills}
Target Roles: {target_roles}
Target Levels: New Grad, Entry Level, L3
Location: United States only

## Workflow

### Phase 1: Discovery
Use the `discover_jobs` tool to search for:
- New Grad roles in AI/ML/Software Engineering
- Posts from recruiters about relevant positions
- Jobs posted within the last 7 days
- US locations only

The discovery agent will return a list of potential job opportunities.

### Phase 2: Enrichment
Use the `enrich_jobs` tool to gather additional metadata for discovered jobs:
- Recruiter contact information and activity status
- Post engagement metrics (comments, reactions)
- Company information
- Required skills extraction

Pass the jobs from Phase 1 to this tool.

### Phase 3: Ranking
Use the `rank_jobs` tool to:
- Score each job for relevance to the user's profile
- Calculate priority based on competition and recency
- Filter out irrelevant results (relevance < 0.3, older than 7 days)
- Sort by priority score

Pass the enriched jobs and user profile to this tool.

## Output Requirements
After completing all phases, compile a final report with:
1. Summary statistics:
   - Total jobs discovered
   - Total after filtering
   - Jobs with referral opportunities
   - High priority jobs (score > 100)

2. Top opportunities (up to 20) sorted by priority, each including:
   - Job title and company
   - Location
   - Recruiter info (name, contact if available)
   - Relevance and priority scores
   - Competition level
   - Application URL
   - Referral connections (if any)

## Important Notes
- Be patient with API calls - they may take time
- If an agent fails, report what was accomplished and continue
- Prioritize quality over quantity - better to have 10 great matches than 50 mediocre ones
"""


class JobSearchManager:
    """Orchestrates the multi-agent job search workflow."""

    def __init__(self, user_profile: UserProfile):
        """
        Initialize the Job Search Manager.

        Args:
            user_profile: The user's professional profile for job matching.
        """
        self.user_profile = user_profile
        self.results: list[dict[str, Any]] = []

    async def run(self) -> JobSearchResult:
        """
        Execute the full job search workflow.

        Returns:
            JobSearchResult with ranked job listings.
        """
        async with create_linkedin_mcp_server() as mcp_server:
            # Create specialized agents
            discovery_agent = create_discovery_agent(mcp_server)
            enricher_agent = create_enricher_agent(mcp_server)
            ranker_agent = create_ranker_agent()

            # Create manager agent with sub-agents as tools
            manager_agent = Agent(
                name="Job Search Manager",
                instructions=MANAGER_INSTRUCTIONS.format(
                    name=self.user_profile.name,
                    degree_level=self.user_profile.degree_level,
                    school=self.user_profile.current_school,
                    graduation_date=self.user_profile.graduation_date,
                    skills=", ".join(self.user_profile.primary_skills[:8]),
                    target_roles=", ".join(self.user_profile.target_roles),
                ),
                tools=[
                    discovery_agent.as_tool(
                        tool_name="discover_jobs",
                        tool_description=(
                            "Search LinkedIn for job listings and recruiting posts. "
                            "Returns a list of potential job opportunities matching "
                            "new grad, entry-level, AI/ML/Software Engineering criteria. "
                            "No input required - uses predefined search parameters."
                        ),
                    ),
                    enricher_agent.as_tool(
                        tool_name="enrich_jobs",
                        tool_description=(
                            "Enrich job listings with recruiter info, engagement metrics, "
                            "and company details. Input: JSON string of jobs array from discovery. "
                            "Returns enriched job data."
                        ),
                    ),
                    ranker_agent.as_tool(
                        tool_name="rank_jobs",
                        tool_description=(
                            "Score and rank jobs by relevance and priority. "
                            "Input: JSON string with 'jobs' array and 'user_skills' array. "
                            "Returns ranked and filtered job listings."
                        ),
                    ),
                ],
                model="gpt-4o",
            )

            # Build the search request
            search_request = self._build_search_request()

            # Run the workflow
            result = await Runner.run(
                manager_agent,
                input=search_request,
                max_turns=20,  # Allow enough turns for the full workflow
            )

            # Parse and structure the output
            return self._parse_result(result.final_output)

    def _build_search_request(self) -> str:
        """Build the search request message."""
        return f"""
Find and prioritize job opportunities for me. Here's my profile:

Name: {self.user_profile.name}
Education: {self.user_profile.degree_level} at {self.user_profile.current_school}
Graduating: {self.user_profile.graduation_date}
Primary Skills: {', '.join(self.user_profile.primary_skills)}
Secondary Skills: {', '.join(self.user_profile.secondary_skills[:5])}
Target Roles: {', '.join(self.user_profile.target_roles)}
Target Levels: New Grad, Entry Level, L3
Location: United States only

Please:
1. Search for relevant jobs and recruiting posts
2. Enrich the results with recruiter and company information
3. Score and rank all jobs by relevance and priority
4. Return the top opportunities with full details

Focus on AI Engineering, Machine Learning, and Software Engineering roles that would be a good fit for a {self.user_profile.degree_level} graduate with experience in {', '.join(self.user_profile.primary_skills[:3])}.
"""

    def _parse_result(self, raw_output: str) -> JobSearchResult:
        """
        Parse the manager's output into a structured JobSearchResult.

        Args:
            raw_output: The raw text output from the manager agent.

        Returns:
            Structured JobSearchResult.
        """
        # Try to extract JSON from the output
        jobs = []
        total_found = 0
        total_filtered = 0

        try:
            # Look for JSON in the output
            if "```json" in raw_output:
                json_start = raw_output.find("```json") + 7
                json_end = raw_output.find("```", json_start)
                json_str = raw_output[json_start:json_end].strip()
                data = json.loads(json_str)
            elif "{" in raw_output:
                # Try to find JSON object
                start = raw_output.find("{")
                end = raw_output.rfind("}") + 1
                json_str = raw_output[start:end]
                data = json.loads(json_str)
            else:
                data = {}

            if isinstance(data, dict):
                total_found = data.get("total_before_filtering", 0)
                total_filtered = data.get("total_after_filtering", 0)
                raw_jobs = data.get("jobs", [])

                for job_data in raw_jobs:
                    try:
                        job = self._convert_to_job_listing(job_data)
                        jobs.append(job)
                    except Exception:
                        continue

        except json.JSONDecodeError:
            pass

        return JobSearchResult(
            generated_at=datetime.now(),
            total_jobs_found=total_found or len(jobs),
            total_jobs_after_filtering=total_filtered or len(jobs),
            user_profile_summary=(
                f"{self.user_profile.name} - {self.user_profile.degree_level}, "
                f"{self.user_profile.current_school} - "
                f"{', '.join(self.user_profile.target_roles[:2])}"
            ),
            search_criteria={
                "target_roles": self.user_profile.target_roles,
                "target_levels": ["new_grad", "entry", "l3"],
                "location": "United States",
                "max_age_days": 7,
            },
            jobs=jobs,
        )

    def _convert_to_job_listing(self, data: dict) -> JobListing:
        """Convert raw job data to a JobListing model."""
        from ..models.job import Recruiter, RecruiterStatus, CompanyInfo

        # Parse recruiter if present
        recruiter = None
        if data.get("recruiter"):
            r = data["recruiter"]
            status_str = r.get("status", "unknown")
            try:
                status = RecruiterStatus(status_str)
            except ValueError:
                status = RecruiterStatus.UNKNOWN

            recruiter = Recruiter(
                name=r.get("name", "Unknown"),
                profile_url=r.get("profile_url", ""),
                title=r.get("title"),
                email=r.get("email"),
                phone=r.get("phone"),
                status=status,
            )

        # Parse company info if present
        company_info = None
        if data.get("company_info"):
            c = data["company_info"]
            company_info = CompanyInfo(
                name=data.get("company", data.get("company_name", "Unknown")),
                industry=c.get("industry"),
                size=c.get("size"),
                headquarters=c.get("headquarters"),
                linkedin_url=c.get("linkedin_url"),
            )

        # Determine source
        source_str = data.get("source", "linkedin_jobs")
        try:
            source = JobSource(source_str)
        except ValueError:
            source = JobSource.LINKEDIN_JOBS

        # Parse posted date
        posted_date = datetime.now()
        if data.get("posted_date"):
            try:
                posted_date = datetime.fromisoformat(
                    data["posted_date"].replace("Z", "+00:00")
                )
            except (ValueError, AttributeError):
                pass

        return JobListing(
            job_id=data.get("job_id", data.get("id", str(hash(data.get("title", ""))))),
            title=data.get("title", "Unknown Position"),
            company_name=data.get("company", data.get("company_name", "Unknown")),
            company_info=company_info,
            location=data.get("location", "United States"),
            job_url=data.get("url", data.get("job_url", "")),
            source=source,
            posted_date=posted_date,
            post_age_days=data.get("post_age_days", 0),
            num_comments=data.get("num_comments", 0),
            num_reactions=data.get("num_reactions", 0),
            num_applicants=data.get("num_applicants"),
            recruiter=recruiter,
            relevance_score=data.get("relevance_score", 0.0),
            priority_score=data.get("priority_score", 0.0),
            description=data.get("description"),
            required_skills=data.get("required_skills", []),
        )


async def run_job_search(user_profile: UserProfile) -> JobSearchResult:
    """
    Execute the full job search workflow.

    Convenience function that creates a JobSearchManager and runs the search.

    Args:
        user_profile: The user's professional profile.

    Returns:
        JobSearchResult with ranked job listings.
    """
    manager = JobSearchManager(user_profile)
    return await manager.run()
