"""Number of NEW applications (not yet opened by an officer), shown next to "Applications" in the sidebar."""
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

from Applicants.models import (Applicant, ApplicantReactivationRequest, ApplicantReinstatementRequest,
                               ApplicantTransferRequest, ApplicantUpdateRequest)

PENDING_MODELS = (Applicant, ApplicantUpdateRequest, ApplicantTransferRequest,
                  ApplicantReactivationRequest, ApplicantReinstatementRequest)


def pending_count():
    """Applications of every kind that no officer has opened yet (they show a NEW label).

    The count falls as soon as an officer opens one.
    """
    return sum(model.objects.filter(viewed_at__isnull=True).count() for model in PENDING_MODELS)


def _is_admin(request):
    user = getattr(request, "user", None)
    return user is not None and user.is_authenticated and user.is_superuser


def pending_applications(request):
    """Template context for the sidebar badge (admin pages, administrators only)."""
    if not (_is_admin(request) and request.path.startswith("/comelec/")):
        return {}
    return {"pending_applications": pending_count()}


@login_required
@require_GET
@never_cache
def pending_applications_count(request):
    """The badge refreshes itself from here every 30 seconds."""
    if not _is_admin(request):
        return JsonResponse({"error": "Permission denied."}, status=403)
    return JsonResponse({"pending": pending_count()})
