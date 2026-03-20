"""
Optional background scheduler to poll Gmail periodically.
Run separately: python -m communication_bot.scheduler

Uses APScheduler (pip install apscheduler) — add to requirements.txt if needed.
"""
import logging
import os

from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)


def run_email_check():
    from .config import load_config
    from .ai_handler import AIHandler
    from .email_handler import EmailHandler

    config = load_config()
    ai = AIHandler(config)
    handler = EmailHandler(config, ai)
    results = handler.process_unread_emails(max_results=20)
    logger.info("Email poll: processed %d messages", len(results))


def main():
    try:
        from apscheduler.schedulers.blocking import BlockingScheduler
    except ImportError:
        raise SystemExit("Install apscheduler: pip install apscheduler")

    interval_minutes = int(os.environ.get("EMAIL_POLL_INTERVAL_MINUTES", "5"))

    scheduler = BlockingScheduler()
    scheduler.add_job(run_email_check, "interval", minutes=interval_minutes, id="email_poll")
    logger.info("Scheduler started — polling every %d minutes", interval_minutes)

    try:
        scheduler.start()
    except (KeyboardInterrupt, SystemExit):
        logger.info("Scheduler stopped.")


if __name__ == "__main__":
    main()
