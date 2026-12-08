from django.contrib import messages
from django.contrib.messages.views import SuccessMessageMixin
from django.db.models import Q
from django.shortcuts import redirect
from django.views.generic import CreateView, DetailView, ListView, UpdateView

from accounts.permissions import StaffRequiredMixin
from activity.models import ActivityLog
from activity.services import build_case_timeline, log_activity
from advocates.models import Advocate
from clients.models import Client
from courts.models import Court

from .forms import CaseFileForm
from .models import CaseFile


class CaseListView(StaffRequiredMixin, ListView):
    model = CaseFile
    template_name = "cases/case_list.html"
    context_object_name = "cases"
    paginate_by = 10

    def get_queryset(self):
        queryset = CaseFile.objects.select_related("client", "advocate")
        query = self.request.GET.get("q", "").strip()
        if query:
            queryset = queryset.filter(
                Q(case_number__icontains=query)
                | Q(title__icontains=query)
                | Q(client__name__icontains=query)
            )
        # Optional filters (added in the feature upgrade).
        for field, choices in self.FILTERS.items():
            value = self.request.GET.get(field, "")
            if value in choices:
                queryset = queryset.filter(**{field: value})
        return queryset

    FILTERS = {
        "status": CaseFile.Status.values,
        "case_type": CaseFile.CaseType.values,
        "priority": CaseFile.Priority.values,
    }

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["query"] = self.request.GET.get("q", "").strip()
        context["filter_options"] = {
            "status": CaseFile.Status.values,
            "case_type": CaseFile.CaseType.values,
            "priority": CaseFile.Priority.values,
        }
        context["selected"] = {field: self.request.GET.get(field, "") for field in self.FILTERS}
        return context


class CaseDetailView(StaffRequiredMixin, DetailView):
    model = CaseFile
    template_name = "cases/case_detail.html"
    context_object_name = "case"

    def get_queryset(self):
        return CaseFile.objects.select_related("client", "advocate")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        # Polymorphism: the same calls work for every case type.
        case_object = self.object.as_case_object()
        context["case_summary"] = case_object.get_case_summary()
        context["case_requirements"] = case_object.get_case_requirements()
        # Feature upgrade: timeline, documents and open tasks for this case.
        context["timeline"] = build_case_timeline(self.object)
        context["documents"] = self.object.documents.select_related("uploaded_by")
        context["open_tasks"] = self.object.tasks.open().select_related("advocate")
        return context


class CaseFormMixin(StaffRequiredMixin, SuccessMessageMixin):
    """Shared settings for Add Case and Edit Case."""

    model = CaseFile
    form_class = CaseFileForm
    template_name = "cases/case_form.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["missing_clients"] = not Client.objects.exists()
        context["missing_advocates"] = not Advocate.objects.exists()
        context["court_directory"] = Court.objects.values_list("name", flat=True)
        return context

    def form_invalid(self, form):
        messages.error(self.request, "Please correct the errors below.")
        return super().form_invalid(form)


class CaseCreateView(CaseFormMixin, CreateView):
    success_message = "Case %(case_number)s was added successfully."
    # Redirects to CaseFile.get_absolute_url (the new case's detail page).

    def form_valid(self, form):
        response = super().form_valid(form)
        log_activity(
            self.request.user,
            ActivityLog.Action.CASE_REGISTERED,
            obj=self.object,
            case=self.object,
            description=f"Case {self.object.case_number} registered for {self.object.client.name}.",
        )
        return response


class CaseUpdateView(CaseFormMixin, UpdateView):
    context_object_name = "case"
    success_message = "Case %(case_number)s was updated successfully."

    def form_valid(self, form):
        old_status = CaseFile.objects.get(pk=self.object.pk).status
        response = super().form_valid(form)
        case = self.object
        changed = [form.fields[name].label for name in form.changed_data if name != "status"]
        if changed:
            log_activity(
                self.request.user,
                ActivityLog.Action.CASE_UPDATED,
                obj=case,
                case=case,
                description="Updated: " + ", ".join(str(label) for label in changed) + ".",
            )
        if case.status != old_status:
            action = (
                ActivityLog.Action.CASE_CLOSED
                if case.is_closed
                else ActivityLog.Action.CASE_STATUS_CHANGED
            )
            log_activity(
                self.request.user,
                action,
                obj=case,
                case=case,
                description=f"Status changed from {old_status} to {case.status}.",
            )
        return response


class CaseCloseView(StaffRequiredMixin, DetailView):
    """GET shows a confirmation page; only POST closes the case. Nothing is deleted."""

    model = CaseFile
    template_name = "cases/case_confirm_close.html"
    context_object_name = "case"

    def post(self, request, *args, **kwargs):
        case = self.get_object()
        old_status = case.status
        if case.close():
            log_activity(
                request.user,
                ActivityLog.Action.CASE_CLOSED,
                obj=case,
                case=case,
                description=f"Case closed (previous status: {old_status}).",
            )
            messages.success(request, f"Case {case.case_number} has been closed.")
        else:
            messages.info(request, f"Case {case.case_number} was already closed.")
        return redirect(case)
