"""Scoring tools for job relevance and priority calculation."""

from agents import function_tool


def _calculate_relevance_score_impl(
    job_title: str,
    job_description: str,
    required_skills: list[str],
    user_skills: list[str],
    user_target_roles: list[str],
) -> float:
    """
    Core implementation of relevance scoring.

    The relevance score considers:
    - Title match with target roles (40% weight)
    - Skill overlap (40% weight)
    - AI/ML keywords in description (20% weight)
    """
    score = 0.0

    # Title match (40% weight)
    title_lower = job_title.lower()
    title_keywords = [
        "ai engineer",
        "ml engineer",
        "machine learning",
        "software engineer",
        "deep learning",
        "data scientist",
        "research engineer",
        "applied scientist",
    ]

    for role in user_target_roles:
        if role.lower() in title_lower:
            score += 0.4
            break
    else:
        # Check for partial matches with common keywords
        for keyword in title_keywords:
            if keyword in title_lower:
                score += 0.3
                break

    # Skill match (40% weight)
    if required_skills and user_skills:
        user_skills_lower = {s.lower() for s in user_skills}
        required_lower = {s.lower() for s in required_skills}
        overlap = len(user_skills_lower & required_lower)
        if required_lower:
            skill_score = min(overlap / len(required_lower), 1.0) * 0.4
            score += skill_score

    # AI/ML keyword match in description (20% weight)
    desc_lower = (job_description or "").lower()
    ai_ml_keywords = [
        "ai",
        "artificial intelligence",
        "ml",
        "machine learning",
        "deep learning",
        "neural network",
        "pytorch",
        "tensorflow",
        "nlp",
        "natural language",
        "computer vision",
        "llm",
        "large language model",
        "transformer",
        "gpt",
        "bert",
    ]
    keyword_matches = sum(1 for kw in ai_ml_keywords if kw in desc_lower)
    score += min(keyword_matches / len(ai_ml_keywords), 1.0) * 0.2

    return round(min(score, 1.0), 3)


def _calculate_priority_score_impl(
    relevance_score: float,
    post_age_days: int,
    num_comments: int,
    num_applicants: int | None,
    recruiter_active: bool,
    has_connection: bool,
) -> float:
    """
    Core implementation of priority scoring.

    Higher score = higher priority. The score considers:
    - Relevance as the base score
    - Recency (newer posts are better)
    - Competition (fewer comments/applicants is better)
    - Recruiter activity
    - Network connections
    """
    # Start with relevance as base (0-100)
    score = relevance_score * 100

    # Recency bonus (max +30 points for same-day posts)
    # Newer posts get higher priority
    recency_bonus = max(0, 30 - (post_age_days * 5))
    score += recency_bonus

    # Low competition bonus (max +20 points)
    # Fewer comments = less competition = higher priority
    if num_comments < 5:
        score += 20
    elif num_comments < 15:
        score += 10
    elif num_comments < 30:
        score += 5

    # Low applicant count bonus (max +15 points)
    if num_applicants is not None:
        if num_applicants < 25:
            score += 15
        elif num_applicants < 50:
            score += 10
        elif num_applicants < 100:
            score += 5

    # Active recruiter bonus (+10 points)
    # Active recruiters are more likely to respond
    if recruiter_active:
        score += 10

    # Connection bonus (+15 points)
    # Having a connection increases referral chances
    if has_connection:
        score += 15

    return round(score, 2)


@function_tool
def calculate_relevance_score(
    job_title: str,
    job_description: str,
    required_skills: list[str],
    user_skills: list[str],
    user_target_roles: list[str],
) -> float:
    """
    Calculate how relevant a job is to the user's profile.

    The relevance score considers:
    - Title match with target roles (40% weight)
    - Skill overlap (40% weight)
    - AI/ML keywords in description (20% weight)

    Args:
        job_title: The job title
        job_description: The job description text
        required_skills: Skills required by the job
        user_skills: User's skills from their profile
        user_target_roles: Roles the user is targeting

    Returns:
        Relevance score between 0.0 and 1.0
    """
    return _calculate_relevance_score_impl(
        job_title, job_description, required_skills, user_skills, user_target_roles
    )


@function_tool
def calculate_priority_score(
    relevance_score: float,
    post_age_days: int,
    num_comments: int,
    num_applicants: int | None,
    recruiter_active: bool,
    has_connection: bool,
) -> float:
    """
    Calculate priority score for ranking jobs.

    Higher score = higher priority. The score considers:
    - Relevance as the base score
    - Recency (newer posts are better)
    - Competition (fewer comments/applicants is better)
    - Recruiter activity
    - Network connections

    Args:
        relevance_score: Job-profile relevance (0-1)
        post_age_days: Days since job was posted
        num_comments: Number of comments on the post
        num_applicants: Number of applicants (if available)
        recruiter_active: Whether recruiter is actively posting
        has_connection: Whether user has connections at company

    Returns:
        Priority score (higher is better, typically 0-200 range)
    """
    return _calculate_priority_score_impl(
        relevance_score, post_age_days, num_comments, num_applicants,
        recruiter_active, has_connection
    )


def score_job_batch(
    jobs: list[dict],
    user_skills: list[str],
    user_target_roles: list[str],
) -> list[dict]:
    """
    Score a batch of jobs for relevance and priority.

    Args:
        jobs: List of job dictionaries with required fields
        user_skills: User's skills
        user_target_roles: User's target roles

    Returns:
        Same jobs with relevance_score and priority_score added
    """
    for job in jobs:
        # Calculate relevance using the implementation function
        relevance = _calculate_relevance_score_impl(
            job_title=job.get("title", ""),
            job_description=job.get("description", ""),
            required_skills=job.get("required_skills", []),
            user_skills=user_skills,
            user_target_roles=user_target_roles,
        )
        job["relevance_score"] = relevance

        # Calculate priority using the implementation function
        recruiter = job.get("recruiter", {})
        recruiter_active = recruiter.get("status") == "actively_recruiting"

        priority = _calculate_priority_score_impl(
            relevance_score=relevance,
            post_age_days=job.get("post_age_days", 0),
            num_comments=job.get("num_comments", 0),
            num_applicants=job.get("num_applicants"),
            recruiter_active=recruiter_active,
            has_connection=len(job.get("connections_at_company", [])) > 0,
        )
        job["priority_score"] = priority

    return jobs
