"""SMS reminders for applicants who still need to have their biometrics taken.

Two messages per visit window, each sent once:
1. on the last day of the window, in the morning;
2. a follow-up FOLLOWUP_DAYS days after the window ends, if they still have not come (only for windows that
   ended within the last FOLLOWUP_WITHIN_DAYS days, so old records are never texted).
They stop as soon as the applicant is verified, deactivated or disapproved. A new window (for example after
another approved request) clears both, so that window gets its own reminders.
Run daily: python manage.py send_biometrics_reminders
"""
import logging
from datetime import timedelta

from django.utils import timezone

from Applicants.models import Applicant

logger = logging.getLogger(__name__)
FOLLOWUP_DAYS = 3
# Windows that ended longer ago than this are not texted (e.g. old records on the first run).
FOLLOWUP_WITHIN_DAYS = 7


def waiting_for_biometrics():
    return (Applicant.objects.filter(status="APPROVED", is_active=True, office_visit_date__isnull=False)
            .exclude(verification_status="VERIFIED"))


def last_day_message(applicant):
    reference = applicant.registration_reference
    return ("Reminder: today is the last day of your office visit window for fingerprints and signature at the "
            "Pio Duran Registration Office." + (f" Ref: {reference}." if reference else ""))


def followup_message(applicant):
    reference = applicant.registration_reference
    return ("You have not yet completed your fingerprints and signature. You may still visit the Pio Duran "
            "Registration Office on any working day." + (f" Ref: {reference}." if reference else ""))


def send_reminders(today=None, dry_run=False):
    """Send the reminders due today. Returns {"last_day": n, "followup": n, "failed": n}."""
    from .views import send_sms
    today = today or timezone.localdate()
    due = [
        ("last_day", "visit_reminder_sent_at", last_day_message,
         waiting_for_biometrics().filter(office_visit_date=today, visit_reminder_sent_at__isnull=True)),
        ("followup", "visit_followup_sent_at", followup_message,
         waiting_for_biometrics().filter(
             office_visit_date__lte=today - timedelta(days=FOLLOWUP_DAYS),
             office_visit_date__gte=today - timedelta(days=FOLLOWUP_DAYS + FOLLOWUP_WITHIN_DAYS),
             visit_followup_sent_at__isnull=True)),
    ]
    counts = {"last_day": 0, "followup": 0, "failed": 0}
    for kind, field, message, applicants in due:
        for applicant in applicants:
            if dry_run:
                counts[kind] += 1
                continue
            try:
                sent = bool(send_sms(applicant.phone, message(applicant)))
            except Exception:
                logger.exception("Biometrics reminder failed: applicant=%s", applicant.pk)
                sent = False
            if sent:  # a failed one is tried again the next day
                Applicant.objects.filter(pk=applicant.pk).update(**{field: timezone.now()})
                counts[kind] += 1
            else:
                counts["failed"] += 1
    return counts
