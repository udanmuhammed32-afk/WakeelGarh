from django.contrib import messages
from django.core.exceptions import NON_FIELD_ERRORS
from django.db.models import Q
from django.urls import reverse_lazy
from django.utils import timezone
from django.views.generic import CreateView, DeleteView, ListView, UpdateView

from accounts.permissions import StaffRequiredMixin
from cases.models import CaseFile

from .forms import HearingForm
from .models import Hearing
from .services import ConflictDetector

FILTERS = {"upcoming": "Upcoming", "past": "Past", "all": "All"}


class HearingListView(StaffRequiredMixin, ListView):
    template_name = "hearings/hearing_list.html"
    context_object_name = "hearings"
    paginate_by = 15

    def get_filter(self):
        value = self.request.GET.get("when", "upcoming")
        return value if value in FILTERS else "upcoming"

    def get_queryset(self):
        today = timezone.localdate()
        hearings = Hearing.objects.select_related("case", "advocate")
        when = self.get_filter()
        if when == "upcoming":
            hearings = hearings.filter(hearing_date__gte=today).order_by(
                "hearing_date", "start_time"
            )
        elif when == "past":
            # most recent past hearing first
            hearings = hearings.filter(hearing_date__lt=today).order_by(
                "-hearing_date", "-start_time"
            )
        else:
            hearings = hearings.order_by("-hearing_date", "-start_time")

        query = self.request.GET.get("q", "").strip()
        if query:
            hearings = hearings.filter(
                Q(case__case_number__icontains=query) | Q(case__title__icontains=query)
            )
        return hearings

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["when"] = self.get_filter()
        context["filters"] = FILTERS
        context["query"] = self.request.GET.get("q", "").strip()
        context["today"] = timezone.localdate()
        return context


class HearingFormMixin(StaffRequiredMixin):
    """Shared by Add and Edit: same form, same validation, same conflict warning."""

    model = Hearing
    form_class = HearingForm
    template_name = "hearings/hearing_form.html"

    def form_invalid(self, form):
        if form.has_error(NON_FIELD_ERRORS, ConflictDetector.ERROR_CODE):
            messages.warning(
                self.request,
                "Scheduling conflict: the selected advocate already has another hearing "
                "during that time. The hearing was NOT saved.",
            )
        else:
            messages.error(self.request, "Please correct the errors below.")
        return super().form_invalid(form)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        form = context["form"]
        context["case_advocates"] = form.case_advocate_map()
        context["conflicts"] = []
        if form.is_bound and form.has_error(NON_FIELD_ERRORS, ConflictDetector.ERROR_CODE):
            data = form.cleaned_data
            context["conflicts"] = ConflictDetector.check_overlap(
                data["advocate"],
                data["hearing_date"],
                data["start_time"],
                data["end_time"],
                exclude_hearing_id=self.object.pk if self.object else None,
            )
        return context


class HearingCreateView(HearingFormMixin, CreateView):
    def get_initial(self):
        """?case=<id> (from a case page) preselects the case and its advocate."""
        initial = super().get_initial()
        case = CaseFile.objects.filter(pk=self.request.GET.get("case") or None).first()
        if case:
            initial.update(case=case, advocate=case.advocate_id, courtroom=case.court_name)
        return initial

    def form_valid(self, form):
        response = super().form_valid(form)
        h = self.object
        messages.success(
            self.request,
            f"Hearing for case {h.case.case_number} scheduled on "
            f"{h.hearing_date:%d %b %Y}, {h.start_time:%H:%M}-{h.end_time:%H:%M}.",
        )
        return response

    def get_success_url(self):
        return reverse_lazy("hearings:list")


class HearingUpdateView(HearingFormMixin, UpdateView):
    context_object_name = "hearing"

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(
            self.request, f"Hearing for case {self.object.case.case_number} was updated."
        )
        return response

    def get_success_url(self):
        return reverse_lazy("hearings:list")


class HearingDeleteView(StaffRequiredMixin, DeleteView):
    """GET shows a confirmation page; only POST deletes. The case and advocate are kept."""

    model = Hearing
    template_name = "hearings/hearing_confirm_delete.html"
    context_object_name = "hearing"
    success_url = reverse_lazy("hearings:list")

    def form_valid(self, form):
        description = str(self.object)
        response = super().form_valid(form)
        messages.success(self.request, f"Hearing {description} was deleted.")
        return response
