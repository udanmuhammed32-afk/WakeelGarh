from django.contrib import messages
from django.contrib.messages.views import SuccessMessageMixin
from django.db.models import Count, ProtectedError, Q, RestrictedError
from django.shortcuts import redirect
from django.urls import reverse_lazy
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from accounts.permissions import StaffRequiredMixin
from activity.models import ActivityLog
from activity.services import log_activity
from hearings.models import Hearing

from .forms import ClientForm
from .models import Client


class ClientListView(StaffRequiredMixin, ListView):
    model = Client
    template_name = "clients/client_list.html"
    context_object_name = "clients"
    paginate_by = 10

    def get_queryset(self):
        queryset = (
            super()
            .get_queryset()
            .annotate(case_count=Count("cases"))
            .order_by(*Client._meta.ordering)  # aggregates ignore Meta.ordering
        )
        query = self.request.GET.get("q", "").strip()
        if query:
            queryset = queryset.filter(
                Q(name__icontains=query) | Q(phone__icontains=query) | Q(email__icontains=query)
            )
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["query"] = self.request.GET.get("q", "").strip()
        return context


class ClientDetailView(StaffRequiredMixin, DetailView):
    model = Client
    template_name = "clients/client_detail.html"
    context_object_name = "client_obj"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        cases = self.object.cases.select_related("advocate")
        context["client_cases"] = cases
        context["active_case_count"] = cases.exclude(status="Closed").count()
        context["client_hearings"] = (
            Hearing.objects.filter(case__client=self.object)
            .select_related("case", "advocate")
            .order_by("-hearing_date", "-start_time")[:15]
        )
        return context


class ClientCreateView(StaffRequiredMixin, SuccessMessageMixin, CreateView):
    model = Client
    form_class = ClientForm
    template_name = "clients/client_form.html"
    success_url = reverse_lazy("clients:list")
    success_message = "Client “%(name)s” was added successfully."

    def form_valid(self, form):
        response = super().form_valid(form)
        log_activity(
            self.request.user,
            ActivityLog.Action.CLIENT_ADDED,
            obj=self.object,
            description=f"Client “{self.object.name}” was added.",
        )
        return response


class ClientUpdateView(StaffRequiredMixin, SuccessMessageMixin, UpdateView):
    model = Client
    form_class = ClientForm
    template_name = "clients/client_form.html"
    context_object_name = "client_obj"
    success_message = "Client “%(name)s” was updated successfully."
    # success_url is not set, so Django redirects to Client.get_absolute_url (detail page).


class ClientDeleteView(StaffRequiredMixin, DeleteView):
    """GET shows a confirmation page; only POST actually deletes."""

    model = Client
    template_name = "clients/client_confirm_delete.html"
    context_object_name = "client_obj"
    success_url = reverse_lazy("clients:list")

    def form_valid(self, form):
        name = self.object.name
        try:
            response = super().form_valid(form)
        except (ProtectedError, RestrictedError):
            # Raised when a CaseFile (Member 3) still points to this client.
            messages.error(
                self.request,
                f"Client “{name}” cannot be deleted because case files are linked to "
                "this client. Remove or reassign those cases first.",
            )
            return redirect(self.object)
        messages.success(self.request, f"Client “{name}” was deleted successfully.")
        return response
