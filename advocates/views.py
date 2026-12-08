import datetime

from django.contrib.messages.views import SuccessMessageMixin
from django.db.models import Count, Q
from django.urls import reverse_lazy
from django.utils import timezone
from django.views.generic import CreateView, DetailView, ListView

from accounts.permissions import StaffRequiredMixin
from activity.models import ActivityLog
from activity.services import log_activity

from .forms import AdvocateForm
from .models import Advocate


class AdvocateListView(StaffRequiredMixin, ListView):
    model = Advocate
    template_name = "advocates/advocate_list.html"
    context_object_name = "advocates"
    paginate_by = 10

    def get_queryset(self):
        queryset = (
            super()
            .get_queryset()
            .annotate(active_case_count=Count("cases", filter=~Q(cases__status="Closed")))
            .order_by(*Advocate._meta.ordering)  # aggregates ignore Meta.ordering
        )
        query = self.request.GET.get("q", "").strip()
        if query:
            queryset = queryset.filter(
                Q(name__icontains=query)
                | Q(phone__icontains=query)
                | Q(email__icontains=query)
                | Q(specialization__icontains=query)
            )
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["query"] = self.request.GET.get("q", "").strip()
        return context


class AdvocateDetailView(StaffRequiredMixin, DetailView):
    model = Advocate
    template_name = "advocates/advocate_detail.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        advocate = self.object
        today = timezone.localdate()
        cases = advocate.cases.select_related("client")
        active_cases = cases.exclude(status="Closed")
        upcoming = advocate.hearings.filter(hearing_date__gte=today).select_related("case")
        context.update(
            advocate_cases=cases,
            active_case_count=active_cases.count(),
            closed_case_count=cases.filter(status="Closed").count(),
            upcoming_hearings=upcoming[:10],
            upcoming_hearing_count=upcoming.count(),
            hearings_next_7_days=upcoming.filter(
                hearing_date__lte=today + datetime.timedelta(days=7)
            ).count(),
            open_task_count=advocate.tasks.open().count(),
        )
        return context


class AdvocateCreateView(StaffRequiredMixin, SuccessMessageMixin, CreateView):
    model = Advocate
    form_class = AdvocateForm
    template_name = "advocates/advocate_form.html"
    success_url = reverse_lazy("advocates:list")
    success_message = "Advocate “%(name)s” was added successfully."

    def form_valid(self, form):
        response = super().form_valid(form)
        log_activity(
            self.request.user,
            ActivityLog.Action.ADVOCATE_ADDED,
            obj=self.object,
            description=f"Advocate “{self.object.name}” was added.",
        )
        return response
