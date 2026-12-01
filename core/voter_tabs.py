"""All / Regular / SK tabs on the officer lists.

SK means the applicant is 15-17 on election day (computed from the birthdate, never stored), so an
applicant moves to Regular by themselves at 18. The tabs work together with every other filter.
"""
from Applicants.eligibility import is_sk, sk_filter

TABS = (("", "All"), ("regular", "Regular"), ("sk", "SK"))


def selected(request):
    voter = request.GET.get("voter", "").strip().lower()
    return voter if voter in {"regular", "sk"} else ""


def matches(voter, applicant):
    return not voter or is_sk(applicant.birthdate) == (voter == "sk")


def filter_queryset(queryset, voter, prefix=""):
    if voter == "sk":
        return queryset.filter(sk_filter(prefix))
    if voter == "regular":
        return queryset.exclude(sk_filter(prefix))
    return queryset


def count(applicants):
    """{"": all, "regular": n, "sk": n} for a list of applicants (one per row)."""
    sk = sum(1 for applicant in applicants if is_sk(applicant.birthdate))
    return {"": len(applicants), "sk": sk, "regular": len(applicants) - sk}


def tabs(request, counts, voter):
    """Links that keep the other filters (search, type, status, dates) and start again at page 1."""
    links = []
    for code, label in TABS:
        params = request.GET.copy()
        params.pop("page", None)
        params.pop("voter", None)
        if code:
            params["voter"] = code
        query = params.urlencode()
        links.append({"code": code, "label": label, "count": counts.get(code, 0),
                      "url": f"?{query}" if query else "?", "active": code == voter})
    return links
