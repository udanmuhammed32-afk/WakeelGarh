"""
Advocate and client portals.

Security rule for every view here: the role mixin checks *who* may open the
page, and every query is then filtered by the logged-in user's own record, so
changing an ID in the URL can only ever return 404 — never someone else's data.
"""

from django.contrib import messages
from django.db.models import Q
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views import View
from django.views.decorators.cache import never_cache
from django.views.generic import ListView, TemplateView

from accounts.permissions import (
    AdvocateRequiredMixin,
    ClientRequiredMixin,
    StaffRequiredMixin,
)
from activity.models import ActivityLog
from activity.services import build_case_timeline
from cases.models import CaseFile
from clients.models import Client
from documents.models import Document
from hearings.models import Hearing
from tasks.models import Task

from .forms import ClientUpdateForm
from .models import ClientUpdate

CLOSED = CaseFile.Status.CLOSED


def _send_file(document):
    try:
        handle = document.file.open("rb")
    except (FileNotFoundError, OSError, ValueError) as exc:
        raise Http404("The file for this document is missing.") from exc
    return FileResponse(handle, as_attachment=True, filename=document.filename)


# ---------------------------------------------------------------------------
# Advocate portal — only cases assigned to the logged-in advocate
# ---------------------------------------------------------------------------


class AdvocateScopeMixin(AdvocateRequiredMixin):
    def my_cases(self):
        return CaseFile.objects.filter(advocate=self.advocate).select_related("client")

    def my_hearings(self):
        return Hearing.objects.filter(case__advocate=self.advocate).select_related("case")

    def my_tasks(self):
        return (
            Task.objects.open()
            .filter(Q(advocate=self.advocate) | Q(case__advocate=self.advocate))
            .select_related("case")
            .distinct()
            .order_by("due_date", "id")
        )


@method_decorator(never_cache, name="dispatch")
class AdvocateDashboardView(AdvocateScopeMixin, TemplateView):
    template_name = "portal/advocate_dashboard.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        today = timezone.localdate()
        cases = self.my_cases()
        context.update(
            {
                "advocate": self.advocate,
                "today": today,
                "active_cases": cases.exclude(status=CLOSED).order_by("-filing_date", "-id"),
                "closed_cases": cases.filter(status=CLOSED).order_by("-updated_at")[:10],
                "upcoming_hearings": self.my_hearings()
                .filter(hearing_date__gte=today)
                .order_by("hearing_date", "start_time")[:10],
                "recent_updates": ActivityLog.objects.filter(case__advocate=self.advocate)
                .select_related("user", "case")
                .order_by("-created_at")[:8],
                "pending_tasks": self.my_tasks()[:8],
                "documents": Document.objects.filter(case__advocate=self.advocate)
                .select_related("case")
                .order_by("-uploaded_at")[:8],
                "clients": Client.objects.filter(cases__advocate=self.advocate)
                .distinct()
                .order_by("name"),
            }
        )
        context["active_count"] = context["active_cases"].count()
        context["overdue_count"] = sum(1 for task in context["pending_tasks"] if task.is_overdue)
        return context


class AdvocateCaseListView(AdvocateScopeMixin, ListView):
    template_name = "portal/advocate_case_list.html"
    context_object_name = "cases"
    paginate_by = 20

    def get_queryset(self):
        cases = self.my_cases().order_by("-filing_date", "-id")
        status = self.request.GET.get("status", "")
        if status in CaseFile.Status.values:
            cases = cases.filter(status=status)
        return cases

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["statuses"] = CaseFile.Status.values
        context["selected_status"] = self.request.GET.get("status", "")
        return context


@method_decorator(never_cache, name="dispatch")
class AdvocateCaseDetailView(AdvocateScopeMixin, TemplateView):
    template_name = "portal/advocate_case_detail.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        case = get_object_or_404(self.my_cases().select_related("advocate"), pk=kwargs["pk"])
        context.update(
            {
                "case": case,
                "today": timezone.localdate(),
                "hearings": case.hearings.order_by("-hearing_date", "-start_time"),
                "documents": case.documents.order_by("-uploaded_at"),
                "tasks": self.my_tasks().filter(case=case),
                "timeline": build_case_timeline(case),
                "sections": case.legal_sections.select_related("act"),
            }
        )
        return context


class AdvocateDocumentDownloadView(AdvocateScopeMixin, View):
    def get(self, request, pk):
        document = get_object_or_404(Document, pk=pk, case__advocate=self.advocate)
        return _send_file(document)


# ---------------------------------------------------------------------------
# Client portal — only the logged-in client's own records, nothing internal
# ---------------------------------------------------------------------------


class ClientScopeMixin(ClientRequiredMixin):
    def my_cases(self):
        return CaseFile.objects.filter(client=self.client_record).select_related("advocate")

    def my_hearings(self):
        # Hearing remarks are internal and are not shown to clients.
        return Hearing.objects.filter(case__client=self.client_record).select_related("case")

    def my_documents(self):
        return Document.objects.filter(
            case__client=self.client_record, shared_with_client=True
        ).select_related("case")

    def my_updates(self):
        return ClientUpdate.objects.filter(case__client=self.client_record).select_related("case")


@method_decorator(never_cache, name="dispatch")
class ClientDashboardView(ClientScopeMixin, TemplateView):
    template_name = "portal/client_dashboard.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        today = timezone.localdate()
        hearings = self.my_hearings()
        context.update(
            {
                "client_record": self.client_record,
                "today": today,
                "cases": self.my_cases().order_by("-filing_date", "-id"),
                "upcoming_hearings": hearings.filter(hearing_date__gte=today).order_by(
                    "hearing_date", "start_time"
                ),
                "past_hearings": hearings.filter(hearing_date__lt=today).order_by(
                    "-hearing_date", "-start_time"
                )[:20],
                "updates": self.my_updates()[:10],
                "documents": self.my_documents().order_by("-uploaded_at"),
            }
        )
        return context


@method_decorator(never_cache, name="dispatch")
class ClientCaseDetailView(ClientScopeMixin, TemplateView):
    template_name = "portal/client_case_detail.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        case = get_object_or_404(self.my_cases(), pk=kwargs["pk"])
        context.update(
            {
                "case": case,
                "today": timezone.localdate(),
                "hearings": case.hearings.order_by("-hearing_date", "-start_time"),
                "updates": self.my_updates().filter(case=case),
                "documents": self.my_documents().filter(case=case).order_by("-uploaded_at"),
            }
        )
        return context


class ClientDocumentDownloadView(ClientScopeMixin, View):
    def get(self, request, pk):
        document = get_object_or_404(self.my_documents(), pk=pk)
        return _send_file(document)


# ---------------------------------------------------------------------------
# Staff: share updates with a client (POST only)
# ---------------------------------------------------------------------------


class ClientUpdateCreateView(StaffRequiredMixin, View):
    http_method_names = ["post"]

    def post(self, request, case_id):
        case = get_object_or_404(CaseFile, pk=case_id)
        form = ClientUpdateForm(request.POST)
        if form.is_valid():
            update = form.save(commit=False)
            update.case = case
            update.created_by = request.user
            update.save()
            messages.success(request, "Update shared with the client.")
        else:
            errors = "; ".join(e for field in form.errors.values() for e in field)
            messages.error(request, f"Update not shared: {errors}")
        return redirect(case.get_absolute_url() + "#client-updates")


class ClientUpdateDeleteView(StaffRequiredMixin, View):
    http_method_names = ["post"]

    def post(self, request, pk):
        update = get_object_or_404(ClientUpdate.objects.select_related("case"), pk=pk)
        case = update.case
        update.delete()
        messages.success(request, "Shared update removed.")
        return redirect(case.get_absolute_url() + "#client-updates")
