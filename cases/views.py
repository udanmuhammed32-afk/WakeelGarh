from django.contrib import messages
from django.contrib.messages.views import SuccessMessageMixin
from django.db.models import Q
from django.shortcuts import redirect
from django.views.generic import CreateView, DetailView, ListView, UpdateView

from accounts.permissions import StaffRequiredMixin
from advocates.models import Advocate
from clients.models import Client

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
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["query"] = self.request.GET.get("q", "").strip()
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
        return context

    def form_invalid(self, form):
        messages.error(self.request, "Please correct the errors below.")
        return super().form_invalid(form)


class CaseCreateView(CaseFormMixin, CreateView):
    success_message = "Case %(case_number)s was added successfully."
    # Redirects to CaseFile.get_absolute_url (the new case's detail page).


class CaseUpdateView(CaseFormMixin, UpdateView):
    context_object_name = "case"
    success_message = "Case %(case_number)s was updated successfully."


class CaseCloseView(StaffRequiredMixin, DetailView):
    """GET shows a confirmation page; only POST closes the case. Nothing is deleted."""

    model = CaseFile
    template_name = "cases/case_confirm_close.html"
    context_object_name = "case"

    def post(self, request, *args, **kwargs):
        case = self.get_object()
        if case.close():
            messages.success(request, f"Case {case.case_number} has been closed.")
        else:
            messages.info(request, f"Case {case.case_number} was already closed.")
        return redirect(case)
