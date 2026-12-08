import calendar
import datetime

from django.contrib import messages
from django.core.exceptions import NON_FIELD_ERRORS
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse_lazy
from django.utils import timezone
from django.views import View
from django.views.generic import (
    CreateView,
    DeleteView,
    DetailView,
    ListView,
    TemplateView,
    UpdateView,
)

from accounts.permissions import StaffRequiredMixin
from activity.models import ActivityLog
from activity.services import log_activity
from cases.models import CaseFile

from .forms import HearingForm
from .models import Hearing
from .services import ConflictDetector

FILTERS = {"upcoming": "Upcoming", "past": "Past", "all": "All"}


def parse_date(value):
    """Return a date from 'YYYY-MM-DD', or None if missing/invalid."""
    try:
        return datetime.date.fromisoformat(value) if value else None
    except ValueError:
        return None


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
        # ?date=YYYY-MM-DD (from the Court Diary) preselects the hearing date.
        day = parse_date(self.request.GET.get("date"))
        if day:
            initial["hearing_date"] = day
        return initial

    def form_valid(self, form):
        response = super().form_valid(form)
        h = self.object
        log_activity(
            self.request.user,
            ActivityLog.Action.HEARING_SCHEDULED,
            obj=h,
            case=h.case,
            description=f"Hearing for case {h.case.case_number} scheduled on "
            f"{h.hearing_date:%d %b %Y}, {h.start_time:%H:%M}-{h.end_time:%H:%M}.",
        )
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


class HearingDetailView(StaffRequiredMixin, DetailView):
    model = Hearing
    template_name = "hearings/hearing_detail.html"
    context_object_name = "hearing"

    def get_queryset(self):
        return Hearing.objects.select_related("case", "case__client", "advocate")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["can_record_outcome"] = self.object.hearing_date <= timezone.localdate()
        return context


class HearingStatusView(StaffRequiredMixin, View):
    """POST only: record a hearing's outcome (Completed / Adjourned) or reset it."""

    http_method_names = ["post"]
    LOG_ACTIONS = {
        Hearing.Status.COMPLETED: ActivityLog.Action.HEARING_COMPLETED,
        Hearing.Status.ADJOURNED: ActivityLog.Action.HEARING_ADJOURNED,
    }

    def post(self, request, pk):
        hearing = get_object_or_404(Hearing.objects.select_related("case"), pk=pk)
        new_status = request.POST.get("status", "")
        if new_status not in Hearing.Status.values:
            messages.error(request, "Unknown hearing status.")
        elif new_status != Hearing.Status.SCHEDULED and hearing.hearing_date > timezone.localdate():
            messages.error(request, "A hearing's outcome can be recorded on or after its date.")
        elif new_status == hearing.status:
            messages.info(request, f"Hearing is already marked {hearing.get_status_display()}.")
        else:
            hearing.status = new_status
            hearing.save(update_fields=["status", "updated_at"])
            if new_status in self.LOG_ACTIONS:
                log_activity(
                    request.user,
                    self.LOG_ACTIONS[new_status],
                    obj=hearing,
                    case=hearing.case,
                    description=f"Hearing of {hearing.hearing_date:%d %b %Y} for case "
                    f"{hearing.case.case_number} marked {hearing.get_status_display()}.",
                )
            messages.success(request, f"Hearing marked {hearing.get_status_display()}.")
        return redirect(hearing.get_detail_url())


class HearingCalendarView(StaffRequiredMixin, TemplateView):
    """Court Diary: month, week or day view of hearings.

    ?view=month|week|day and ?date=YYYY-MM-DD (any day inside the period shown).
    """

    template_name = "hearings/hearing_calendar.html"
    VIEWS = {"month": "Month", "week": "Week", "day": "Day"}

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        today = timezone.localdate()
        view = self.request.GET.get("view", "month")
        view = view if view in self.VIEWS else "month"
        anchor = parse_date(self.request.GET.get("date")) or today

        if view == "month":
            weeks = calendar.Calendar(firstweekday=0).monthdatescalendar(anchor.year, anchor.month)
            start, end = weeks[0][0], weeks[-1][-1]
            first = anchor.replace(day=1)
            previous = (first - datetime.timedelta(days=1)).replace(day=1)
            following = (first + datetime.timedelta(days=32)).replace(day=1)
            title = f"{anchor:%B %Y}"
        elif view == "week":
            start = anchor - datetime.timedelta(days=anchor.weekday())  # Monday
            end = start + datetime.timedelta(days=6)
            weeks = [[start + datetime.timedelta(days=i) for i in range(7)]]
            previous, following = start - datetime.timedelta(days=7), end + datetime.timedelta(1)
            title = f"{start:%d %b} – {end:%d %b %Y}"
        else:
            start = end = anchor
            weeks = [[anchor]]
            previous, following = anchor - datetime.timedelta(1), anchor + datetime.timedelta(1)
            title = f"{anchor:%A, %d %B %Y}"

        hearings = Hearing.objects.filter(hearing_date__range=(start, end)).select_related(
            "case", "advocate"
        )
        by_day = {}
        for hearing in hearings:
            by_day.setdefault(hearing.hearing_date, []).append(hearing)

        context.update(
            view=view,
            views=self.VIEWS,
            anchor=anchor,
            today=today,
            title=title,
            previous=previous,
            following=following,
            weekday_names=["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"],
            weeks=[
                [
                    {
                        "date": day,
                        "in_period": view != "month" or day.month == anchor.month,
                        "is_today": day == today,
                        "is_past": day < today,
                        "hearings": by_day.get(day, []),
                    }
                    for day in week
                ]
                for week in weeks
            ],
            total=len(hearings),
        )
        return context
