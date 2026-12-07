"""Daily: text applicants whose biometrics visit window ends today, or ended a few days ago."""
from django.core.management.base import BaseCommand

from core.reminders import FOLLOWUP_DAYS, send_reminders


class Command(BaseCommand):
    help = "Send biometrics reminder SMS (last day of the visit window, and a follow-up afterwards)."

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true", help="Only count who would be texted.")

    def handle(self, *args, **options):
        counts = send_reminders(dry_run=options["dry_run"])
        prefix = "Would send" if options["dry_run"] else "Sent"
        self.stdout.write(self.style.SUCCESS(
            f"{prefix}: {counts['last_day']} last-day reminder(s), {counts['followup']} follow-up(s) "
            f"({FOLLOWUP_DAYS} days after the window). Failed: {counts['failed']}."))
