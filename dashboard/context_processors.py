"""
Navigation data for every page: which sidebar item is active, and breadcrumbs.

Breadcrumbs are built from the URL name, e.g. clients:update gives
"Dashboard / Clients / Edit". A template can still override
{% block breadcrumbs %} when it needs something more specific.
"""

from django.urls import NoReverseMatch, reverse

# namespace -> (label, list URL name)
SECTIONS = {
    "clients": ("Clients", "clients:list"),
    "advocates": ("Advocates", "advocates:list"),
    "cases": ("Cases", "cases:list"),
    "legal_sections": ("Legal Library", "legal_sections:list"),
    "hearings": ("Hearings", "hearings:list"),
    "tasks": ("Tasks", "tasks:list"),
    "documents": ("Documents", "documents:list"),
    "courts": ("Court Directory", "courts:list"),
    "notes": ("Cases", "cases:list"),
    "activity": ("Activity Log", "activity:list"),
}

# url name -> page label shown as the last breadcrumb
PAGE_LABELS = {
    "create": "Add New",
    "update": "Edit",
    "detail": "Details",
    "delete": "Delete",
    "close": "Close Case",
    "search": "Search",
    "act_detail": "Act",
    "section_detail": "Section",
    "manage_case_sections": "Link Sections",
    "calendar": "Court Diary",
    "reports": "Reports",
}

# (namespace, url name) pairs that have their own sidebar entry
NAV_KEYS = {
    ("hearings", "calendar"): "calendar",
    ("dashboard", "search"): "search",
    ("dashboard", "reports"): "reports",
}


def _url(name):
    try:
        return reverse(name)
    except NoReverseMatch:
        return ""


def navigation(request):
    match = getattr(request, "resolver_match", None)
    if match is None or not request.user.is_authenticated:
        return {}

    namespace, url_name = match.namespace, match.url_name
    nav_key = NAV_KEYS.get((namespace, url_name), namespace)

    breadcrumbs = []
    if not (namespace == "dashboard" and url_name == "home"):
        breadcrumbs.append({"label": "Dashboard", "url": _url("dashboard:home")})
        if namespace in SECTIONS and url_name != "calendar":
            label, list_name = SECTIONS[namespace]
            is_list = url_name == "list"
            breadcrumbs.append({"label": label, "url": "" if is_list else _url(list_name)})
        if url_name != "list" and url_name in PAGE_LABELS:
            breadcrumbs.append({"label": PAGE_LABELS[url_name], "url": ""})

    return {"nav_key": nav_key, "breadcrumbs": breadcrumbs}
