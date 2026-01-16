"""Scheduler for automated job searches."""

import asyncio
import logging
from datetime import datetime
from pathlib import Path
from typing import Optional

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from .config import settings
from .models.user_profile import UserProfile
from .agents.manager import run_job_search
from .output.formatter import format_job_report, OutputFormat

logger = logging.getLogger(__name__)


class JobSearchScheduler:
    """Manages scheduled job searches."""

    def __init__(
        self,
        user_profile: UserProfile,
        output_dir: Optional[Path] = None,
    ):
        """
        Initialize the scheduler.

        Args:
            user_profile: User profile for job matching.
            output_dir: Directory to save job reports.
        """
        self.user_profile = user_profile
        self.output_dir = output_dir or Path(settings.output_dir)
        self.scheduler = AsyncIOScheduler()
        self._is_running = False

    def configure(
        self,
        frequency: str = "daily",
        time: str = "09:00",
        day_of_week: str = "mon",
    ) -> None:
        """
        Configure the scheduler.

        Args:
            frequency: "daily" or "weekly"
            time: Time to run in HH:MM format (24-hour)
            day_of_week: Day of week for weekly runs (mon, tue, wed, etc.)
        """
        hour, minute = map(int, time.split(":"))

        if frequency == "daily":
            trigger = CronTrigger(hour=hour, minute=minute)
            logger.info(f"Configured daily job search at {time}")
        elif frequency == "weekly":
            trigger = CronTrigger(
                day_of_week=day_of_week,
                hour=hour,
                minute=minute,
            )
            logger.info(f"Configured weekly job search on {day_of_week} at {time}")
        else:
            raise ValueError(f"Invalid frequency: {frequency}. Use 'daily' or 'weekly'")

        # Remove existing job if any
        if self.scheduler.get_job("job_search"):
            self.scheduler.remove_job("job_search")

        # Add the new job
        self.scheduler.add_job(
            self._run_search,
            trigger,
            id="job_search",
            name="Scheduled Job Search",
            replace_existing=True,
        )

    async def _run_search(self) -> None:
        """Execute a job search and save results."""
        logger.info(f"Starting scheduled job search at {datetime.now()}")

        try:
            # Run the search
            result = await run_job_search(self.user_profile)

            # Save the report
            output_path = format_job_report(
                result,
                output_format=OutputFormat.MARKDOWN,
                output_dir=self.output_dir,
            )

            logger.info(f"Job search completed. Found {result.total_jobs_after_filtering} jobs.")
            logger.info(f"Report saved to: {output_path}")

            # Notify if high-priority jobs found
            if result.high_priority_count > 0:
                await self._notify_new_jobs(result)

        except Exception as e:
            logger.error(f"Job search failed: {e}")

    async def _notify_new_jobs(self, result) -> None:
        """
        Send notification about new high-priority jobs.

        Override this method to customize notifications (email, desktop, etc.)
        """
        logger.info(
            f"Found {result.high_priority_count} high-priority jobs! "
            f"Check the latest report."
        )

        # Desktop notification (optional, requires plyer)
        try:
            from plyer import notification

            notification.notify(
                title="New Job Opportunities Found!",
                message=(
                    f"Found {result.high_priority_count} high-priority jobs. "
                    f"Check the report for details."
                ),
                app_name="Job Search Agent",
                timeout=10,
            )
        except ImportError:
            pass  # plyer not installed

    def start(self) -> None:
        """Start the scheduler."""
        if not self._is_running:
            self.scheduler.start()
            self._is_running = True
            logger.info("Job search scheduler started")

    def stop(self) -> None:
        """Stop the scheduler."""
        if self._is_running:
            self.scheduler.shutdown()
            self._is_running = False
            logger.info("Job search scheduler stopped")

    def run_now(self) -> None:
        """Trigger an immediate job search."""
        asyncio.create_task(self._run_search())

    @property
    def next_run_time(self) -> Optional[datetime]:
        """Get the next scheduled run time."""
        job = self.scheduler.get_job("job_search")
        return job.next_run_time if job else None


async def run_scheduler(
    user_profile: UserProfile,
    frequency: str = "daily",
    time: str = "09:00",
    day_of_week: str = "mon",
    output_dir: Optional[Path] = None,
) -> None:
    """
    Run the scheduler indefinitely.

    This is the main entry point for running the scheduler as a service.

    Args:
        user_profile: User profile for job matching.
        frequency: "daily" or "weekly"
        time: Time to run in HH:MM format
        day_of_week: Day of week for weekly runs
        output_dir: Directory to save reports
    """
    scheduler = JobSearchScheduler(user_profile, output_dir)
    scheduler.configure(frequency, time, day_of_week)
    scheduler.start()

    logger.info(f"Scheduler running. Next run: {scheduler.next_run_time}")

    try:
        # Keep the scheduler running
        while True:
            await asyncio.sleep(60)
    except (KeyboardInterrupt, asyncio.CancelledError):
        scheduler.stop()
        logger.info("Scheduler stopped by user")
