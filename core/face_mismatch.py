"""The officer compared the selfie with the ID, found they do not match, and tells the applicant by SMS.

The application stays Pending / Review: the applicant visits the office with the ID, then the officer
approves or disapproves it. The SMS is sent once; a failed SMS is not recorded, so it can be sent again.
"""
import logging

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect
from django.utils import timezone
from django.views.decorators.http import require_POST

from Applicants.models import Applicant

logger = logging.getLogger(__name__)
TAG = "face-mismatch"
OPEN_STATUSES = {"PENDING", "REVIEW"}


def can_send(applicant):
    return applicant.status in OPEN_STATUSES and applicant.face_mismatch_sms_at is None and bool(applicant.phone)


def face_mismatch_message(applicant):
    from .views import sms_name
    reference = f" (Ref: {applicant.registration_reference})" if applicant.registration_reference else ""
    return (f"Hi {sms_name(applicant)}, the selfie in your registration{reference} does not match the photo "
            "on your ID. Please visit the Pio Duran Registration Office with your valid ID for verification.")


@login_required
@require_POST
def face_mismatch_sms(request, applicant_id):
    from .views import admin_superuser_required, normalized_phone, send_sms
    access = admin_superuser_required(request)
    if access:
        return access
    back = redirect("admin-application-new-detail", application_id=applicant_id)
    with transaction.atomic():
        applicant = get_object_or_404(Applicant.objects.select_for_update(), pk=applicant_id)
        if applicant.face_mismatch_sms_at is not None:
            messages.info(request, "The face mismatch SMS was already sent.", extra_tags=TAG)
            return back
        if applicant.status not in OPEN_STATUSES:
            messages.error(request, "Only a pending application can be sent this SMS.", extra_tags=TAG)
            return back
        if not normalized_phone(applicant.phone):
            messages.error(request, "The applicant has no valid mobile number.", extra_tags=TAG)
            return back
        try:
            sent = bool(send_sms(applicant.phone, face_mismatch_message(applicant)))
        except Exception:
            logger.exception("Face mismatch SMS failed: applicant=%s", applicant.pk)
            sent = False
        if not sent:
            messages.error(request, "The SMS was not sent. Please try again.", extra_tags=TAG)
            return back
        applicant.face_mismatch_sms_at = timezone.now()
        applicant.face_mismatch_sms_by = request.user
        applicant.save(update_fields=["face_mismatch_sms_at", "face_mismatch_sms_by"])
    messages.success(request, "SMS sent: the applicant was asked to visit the office with their valid ID.", extra_tags=TAG)
    return back
