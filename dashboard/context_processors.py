"""
Navigation data for every page: which sidebar item is active, and breadcrumbs.

Breadcrumbs are built from the URL name, e.g. clients:update gives
"Dashboard / Clients / Edit". A template can still override
{% block breadcrumbs %} when it needs something more specific.
"""

from django.urls import NoReverseMatch, reverse

from accounts.permissions import ROLE_ADMIN, ROLE_LABELS, get_role_home_url, get_user_role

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
    "accounts": ("User Accounts", "accounts:users"),
    "lawyers": ("Lawyer Verification", "lawyers:verification"),
    "requirements": ("Legal Requirements", "requirements:list"),
    "appointments": ("Appointments", "appointments:list"),
    "notifications": ("Notifications", "notifications:list"),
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
    "user_create": "Create Login",
    "user_password": "Reset Password",
    "password_change": "Change Password",
    "password_change_done": "Password Changed",
    "review": "Review",
    "open_case": "Open Case File",
    "reschedule": "Reschedule",
}

# Portal (client / lawyer) sidebar keys: (namespace, url name) -> key; else the namespace.
PORTAL_NAV_KEYS = {
    ("portal", "advocate_dashboard"): "dashboard",
    ("portal", "client_dashboard"): "dashboard",
    ("portal", "advocate_cases"): "cases",
    ("portal", "advocate_case"): "cases",
    ("portal", "client_case"): "cases",
    ("portal", "client_profile"): "profile",
    ("lawyers", "edit_profile"): "profile",
    ("lawyers", "availability"): "availability",
    ("lawyers", "saved"): "saved",
    ("appointments", "schedule"): "schedule",
    ("appointments", "book"): "lawyers",
    ("accounts", "password_change"): "password_change",
    ("accounts", "password_change_done"): "password_change",
}

# (namespace, url name) pairs that have their own sidebar entry
NAV_KEYS = {
    ("hearings", "calendar"): "calendar",
    ("dashboard", "search"): "search",
    ("dashboard", "reports"): "reports",
    ("accounts", "password_change"): "password_change",
    ("accounts", "password_change_done"): "password_change",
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

    role = get_user_role(request.user)
    role_context = {
        "unread_notifications": request.user.notifications.filter(is_read=False).count(),
        "user_role": role,
        "user_role_label": ROLE_LABELS.get(role, ""),
        "role_home_url": get_role_home_url(request.user),
    }
    namespace, url_name = match.namespace, match.url_name
    if role != ROLE_ADMIN:
        # Portal users get their own sidebar and no staff breadcrumbs.
        key = PORTAL_NAV_KEYS.get((namespace, url_name), namespace)
        return {**role_context, "nav_key": key, "breadcrumbs": []}

    nav_key = NAV_KEYS.get((namespace, url_name), namespace)
    if namespace == "lawyers" and url_name not in ("verification", "review"):
        nav_key = "lawyers_directory"
    section = namespace
    if namespace == "accounts" and not url_name.startswith("user"):
        section = ""  # e.g. Change Password is not part of User Accounts

    breadcrumbs = []
    if not (namespace == "dashboard" and url_name == "home"):
        breadcrumbs.append({"label": "Dashboard", "url": _url("dashboard:home")})
        if section == "lawyers" and nav_key == "lawyers_directory":
            section = ""
        if section in SECTIONS and url_name != "calendar":
            label, list_name = SECTIONS[section]
            is_list = url_name in ("list", "users", "verification")
            breadcrumbs.append({"label": label, "url": "" if is_list else _url(list_name)})
        if url_name != "list" and url_name in PAGE_LABELS:
            breadcrumbs.append({"label": PAGE_LABELS[url_name], "url": ""})

    return {**role_context, "nav_key": nav_key, "breadcrumbs": breadcrumbs}
