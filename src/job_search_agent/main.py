"""Main entry point for the Job Search Agent."""

import argparse
import asyncio
import json
import logging
import sys
from pathlib import Path

from .config import settings
from .models.user_profile import UserProfile
from .agents.manager import run_job_search
from .scheduler import run_scheduler, JobSearchScheduler
from .output.formatter import format_job_report, OutputFormat

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
    ],
)
logger = logging.getLogger(__name__)


def load_user_profile(profile_path: Path) -> UserProfile:
    """Load user profile from JSON file."""
    with open(profile_path, encoding="utf-8") as f:
        data = json.load(f)
    return UserProfile(**data)


async def run_once(user_profile: UserProfile, output_dir: Path) -> str:
    """
    Run a single job search and save results.

    Args:
        user_profile: User profile for job matching.
        output_dir: Directory to save the report.

    Returns:
        Path to the generated report.
    """
    logger.info(f"Starting job search for {user_profile.name}...")
    logger.info(f"Target roles: {', '.join(user_profile.target_roles)}")
    logger.info(f"Location: United States")
    logger.info("-" * 50)

    # Run the search
    result = await run_job_search(user_profile)

    # Generate report
    output_path = format_job_report(
        result,
        output_format=OutputFormat.MARKDOWN,
        output_dir=output_dir,
    )

    logger.info("-" * 50)
    logger.info(f"Search complete!")
    logger.info(f"  Total jobs found: {result.total_jobs_found}")
    logger.info(f"  After filtering: {result.total_jobs_after_filtering}")
    logger.info(f"  High priority: {result.high_priority_count}")
    logger.info(f"  With referral opportunity: {result.with_referral_count}")
    logger.info(f"Report saved to: {output_path}")

    return output_path


def main() -> None:
    """Main CLI entry point."""
    parser = argparse.ArgumentParser(
        description="Job Search Agent - Find and prioritize job opportunities",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Run a single search
  python -m job_search_agent

  # Run with custom profile
  python -m job_search_agent --profile /path/to/profile.json

  # Run scheduled (daily at 9 AM)
  python -m job_search_agent --schedule daily --time 09:00

  # Run scheduled (weekly on Monday)
  python -m job_search_agent --schedule weekly --time 09:00 --day mon
        """,
    )

    parser.add_argument(
        "--profile",
        type=Path,
        default=Path("data/user_profile.json"),
        help="Path to user profile JSON file",
    )

    parser.add_argument(
        "--output",
        type=Path,
        default=Path(settings.output_dir),
        help="Output directory for reports",
    )

    parser.add_argument(
        "--schedule",
        choices=["daily", "weekly"],
        help="Run on a schedule instead of once",
    )

    parser.add_argument(
        "--time",
        default="09:00",
        help="Time to run scheduled searches (HH:MM, 24-hour format)",
    )

    parser.add_argument(
        "--day",
        default="mon",
        choices=["mon", "tue", "wed", "thu", "fri", "sat", "sun"],
        help="Day of week for weekly schedule",
    )

    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="Enable verbose logging",
    )

    args = parser.parse_args()

    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)

    # Load user profile
    try:
        user_profile = load_user_profile(args.profile)
        logger.info(f"Loaded profile for: {user_profile.name}")
    except FileNotFoundError:
        logger.error(f"Profile not found: {args.profile}")
        logger.info("Create a profile at data/user_profile.json or specify --profile")
        sys.exit(1)
    except Exception as e:
        logger.error(f"Failed to load profile: {e}")
        sys.exit(1)

    # Create output directory
    args.output.mkdir(parents=True, exist_ok=True)

    # Run the appropriate mode
    if args.schedule:
        logger.info(f"Starting scheduled mode: {args.schedule} at {args.time}")
        asyncio.run(
            run_scheduler(
                user_profile=user_profile,
                frequency=args.schedule,
                time=args.time,
                day_of_week=args.day,
                output_dir=args.output,
            )
        )
    else:
        asyncio.run(run_once(user_profile, args.output))


if __name__ == "__main__":
    main()
