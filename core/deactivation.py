"""Deactivate a voter registration (RA 8189, Sec. 27), and close the record when it becomes active again.

The system has no record of who voted, so an officer deactivates from the COMELEC list. The applicant
gets an SMS and may file an Application for Reactivation; its approval makes the registration active.
"""
import logging

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from Applicants.models import Applicant, VoterDeactivation

logger = logging.getLogger(__name__)
CONFIRM_WORD = "DEACTIVATE"


def _back(request):
    target = request.POST.get("next", "")
    if url_has_allowed_host_and_scheme(target, allowed_hosts={request.get_host()}, require_https=request.is_secure()):
        return target
    return "admin-applicants"


def deactivation_sms(applicant, record):
    from .views import normalized_phone, send_sms
    number = normalized_phone(applicant.phone)
    if not number:
        return False
    reason = "you did not vote in two successive regular elections" if record.reason == "FAILED_TO_VOTE" \
        else record.get_reason_display().lower()
    message = (f"Your voter registration {applicant.registration_reference} was deactivated because {reason}. "
               "File an Application for Reactivation or visit the Pio Duran Registration Office.")
    try:
        return bool(send_sms(number, message))
    except Exception:  # an SMS failure must not undo the deactivation
        logger.exception("Deactivation SMS failed: applicant=%s", applicant.pk)
        return False


@login_required
@require_POST
def deactivate_applicant(request, applicant_id):
    from .views import admin_superuser_required
    access = admin_superuser_required(request)
    if access:
        return access
    applicant = get_object_or_404(Applicant, pk=applicant_id)
    back = _back(request)
    reason = request.POST.get("reason", "")
    if request.POST.get("confirm_text", "").strip() != CONFIRM_WORD:
        messages.error(request, f"{applicant} was not deactivated. Type {CONFIRM_WORD} to confirm.")
        return redirect(back)
    if reason not in dict(VoterDeactivation.REASONS):
        messages.error(request, f"{applicant} was not deactivated. Choose the reason.")
        return redirect(back)
    if not applicant.is_active:
        messages.info(request, f"{applicant} is already deactivated.")
        return redirect(back)

    record = VoterDeactivation.objects.create(applicant=applicant, reason=reason, officer=request.user,
                                              notes=request.POST.get("notes", "").strip()[:500])
    Applicant.objects.filter(pk=applicant.pk).update(is_active=False)
    applicant.is_active = False
    logger.warning("Voter deactivated: applicant=%s reason=%s by=%s", applicant.pk, reason, request.user.get_username())
    sent = deactivation_sms(applicant, record)
    messages.success(request, f"{applicant} was deactivated." + ("" if sent else " The SMS could not be sent."))
    return redirect(back)


def close_deactivation(applicant):
    """Mark open deactivation records as reactivated (call when the registration becomes active again)."""
    VoterDeactivation.objects.filter(applicant=applicant, reactivated_at__isnull=True).update(
        reactivated_at=timezone.now())
