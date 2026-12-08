from django.db.models import Count, Q
from django.shortcuts import redirect
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from django.views.generic import TemplateView

from accounts.permissions import ROLE_ADMIN, StaffRequiredMixin, get_role_home_url, get_user_role

from . import services

SEARCH_LIMIT = 10  # results shown per category


# never_cache stops the browser "Back" button from showing the dashboard after logout.
@method_decorator(never_cache, name="dispatch")
class DashboardView(StaffRequiredMixin, TemplateView):
    template_name = "dashboard/index.html"

    def dispatch(self, request, *args, **kwargs):
        # Advocates and clients who open "/" are sent to their own dashboard.
        role = get_user_role(request.user)
        if role and role != ROLE_ADMIN:
            return redirect(get_role_home_url(request.user))
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(services.get_dashboard_context())
        return context


class GlobalSearchView(StaffRequiredMixin, TemplateView):
    """One search box for clients, advocates, cases, acts, sections and hearings."""

    template_name = "dashboard/search.html"

    def get_context_data(self, **kwargs):
        # Imported here so the dashboard itself never depends on other apps at import time.
        from advocates.models import Advocate
        from cases.models import CaseFile
        from clients.models import Client
        from hearings.models import Hearing
        from legal_sections.models import LegalAct
        from legal_sections.services import search_sections

        context = super().get_context_data(**kwargs)
        query = " ".join(self.request.GET.get("q", "").split())
        context["query"] = query
        context["groups"] = []
        if len(query) < 2:
            context["too_short"] = bool(query)
            return context

        groups = [
            {
                "key": "clients",
                "title": "Clients",
                "icon": "bi-people",
                "results": Client.objects.filter(
                    Q(name__icontains=query) | Q(phone__icontains=query) | Q(email__icontains=query)
                ),
            },
            {
                "key": "advocates",
                "title": "Advocates",
                "icon": "bi-person-badge",
                "results": Advocate.objects.filter(
                    Q(name__icontains=query)
                    | Q(phone__icontains=query)
                    | Q(email__icontains=query)
                    | Q(bar_registration_number__icontains=query)
                    | Q(specialization__icontains=query)
                ),
            },
            {
                "key": "cases",
                "title": "Cases",
                "icon": "bi-briefcase",
                "results": CaseFile.objects.select_related("client").filter(
                    Q(case_number__icontains=query)
                    | Q(title__icontains=query)
                    | Q(client__name__icontains=query)
                    | Q(court_name__icontains=query)
                ),
            },
            {
                "key": "acts",
                "title": "Legal Acts",
                "icon": "bi-journal-bookmark",
                "results": LegalAct.objects.filter(
                    Q(name__icontains=query) | Q(short_name__icontains=query)
                ),
            },
            {
                "key": "sections",
                "title": "Legal Sections",
                "icon": "bi-paragraph",
                "results": search_sections(query),
            },
            {
                "key": "hearings",
                "title": "Hearings",
                "icon": "bi-calendar-event",
                "results": Hearing.objects.select_related("case", "advocate").filter(
                    Q(case__case_number__icontains=query)
                    | Q(case__title__icontains=query)
                    | Q(courtroom__icontains=query)
                    | Q(advocate__name__icontains=query)
                ),
            },
        ]
        for group in groups:
            group["total"] = group["results"].count()
            group["results"] = list(group["results"][:SEARCH_LIMIT])
        context["groups"] = groups
        context["total"] = sum(group["total"] for group in groups)
        return context


class ReportsView(StaffRequiredMixin, TemplateView):
    """Printable chamber reports (plain HTML + print CSS, no PDF library)."""

    template_name = "dashboard/reports.html"

    def get_context_data(self, **kwargs):
        from advocates.models import Advocate
        from cases.models import CaseFile
        from clients.models import Client
        from hearings.models import Hearing

        context = super().get_context_data(**kwargs)
        today = timezone.localdate()
        total_cases = CaseFile.objects.count()

        def with_percent(rows):
            return [
                {
                    "label": label,
                    "count": count,
                    "pct": round(count * 100 / total_cases) if total_cases else 0,
                }
                for label, count in rows
            ]

        status_counts = dict(
            CaseFile.objects.values_list("status").annotate(total=Count("id")).order_by()
        )
        type_counts = dict(
            CaseFile.objects.values_list("case_type").annotate(total=Count("id")).order_by()
        )
        context.update(
            generated_at=timezone.localtime(),
            total_cases=total_cases,
            cases_by_status=with_percent(
                (status, status_counts.get(status, 0)) for status in CaseFile.Status.values
            ),
            cases_by_type=with_percent(
                (case_type, type_counts.get(case_type, 0)) for case_type in CaseFile.CaseType.values
            ),
            clients=Client.objects.annotate(case_count=Count("cases")).order_by("name"),
            advocates=Advocate.objects.annotate(
                active_cases=Count("cases", filter=~Q(cases__status="Closed")),
                total_cases=Count("cases"),
            ).order_by("-active_cases", "name"),
            upcoming_hearings=Hearing.objects.filter(hearing_date__gte=today)
            .select_related("case", "advocate")
            .order_by("hearing_date", "start_time"),
            finished_cases=CaseFile.objects.filter(status__in=["Decided", "Closed"])
            .select_related("client", "advocate")
            .order_by("-updated_at"),
        )
        return context
