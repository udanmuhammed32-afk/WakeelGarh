"""Consultation appointments for clients, lawyers and the Super Admin.

Every query is scoped with visible_appointments(user), so changing an ID in the
URL can never show or change someone else's appointment. All state changes are
POST requests and go through appointments.services (which applies the rules).
"""

import datetime

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.utils import timezone
from django.views import View
from django.views.generic import DetailView, FormView, ListView, TemplateView

from accounts.permissions import (
    ROLE_ADMIN,
    ROLE_ADVOCATE,
    ROLE_CLIENT,
    AdvocateRequiredMixin,
    AnyRoleRequiredMixin,
    ClientRequiredMixin,
    advocate_of,
    client_of,
    get_user_role,
)
from activity.models import ActivityLog
from activity.services import log_activity
from advocates.models import Advocate
from cases.models import CaseFile
from hearings.models import Hearing
from notifications.services import Event, notify, user_of
from requirements.models import LegalRequirement, MeetingMode

from . import services
from .forms import BookingForm, CaseFromAppointmentForm, RescheduleForm, default_end
from .models import Appointment

Status = Appointment.Status


def visible_appointments(user):
    role = get_user_role(user)
    appointments = Appointment.objects.select_related("client", "advocate", "requirement", "case")
    if role == ROLE_ADMIN:
        return appointments
    if role == ROLE_CLIENT:
        return appointments.filter(client=client_of(user))
    if role == ROLE_ADVOCATE:
        return appointments.filter(advocate=advocate_of(user))
    return appointments.none()


def party_of(user, appointment):
    """'client', 'lawyer' or None for this user and appointment."""
    if client_of(user) == appointment.client:
        return Appointment.Party.CLIENT
    if advocate_of(user) == appointment.advocate:
        return Appointment.Party.LAWYER
    return None


# ---------------------------------------------------------------------------
# Booking (client)
# ---------------------------------------------------------------------------


class BookAppointmentView(ClientRequiredMixin, FormView):
    template_name = "appointments/book.html"
    form_class = BookingForm

    def dispatch(self, request, *args, **kwargs):
        self.lawyer = get_object_or_404(Advocate.public_queryset(), pk=kwargs["lawyer_pk"])
        return super().dispatch(request, *args, **kwargs)

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["client"] = self.client_record
        return kwargs

    def get_initial(self):
        initial = {"meeting_mode": MeetingMode.LAWYER_OFFICE}
        params = self.request.GET
        try:
            if params.get("date"):
                initial["date"] = datetime.date.fromisoformat(params["date"])
            if params.get("start"):
                start = datetime.time.fromisoformat(params["start"])
                initial["start_time"] = start
                initial["end_time"] = default_end(start, self.lawyer.appointment_minutes)
        except ValueError:
            pass
        req_id = params.get("requirement", "")
        if req_id.isdigit():
            requirement = LegalRequirement.objects.filter(
                pk=req_id, client=self.client_record
            ).first()
            if requirement:
                initial["requirement"] = requirement
                initial["meeting_mode"] = requirement.meeting_type
        return initial

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["lawyer"] = self.lawyer
        context["availability"] = services.upcoming_availability(self.lawyer, days=14)
        return context

    def form_valid(self, form):
        data = form.cleaned_data
        venue = data["venue"]
        if data["meeting_mode"] == MeetingMode.LAWYER_OFFICE and not venue.strip():
            venue = ", ".join(part for part in (self.lawyer.address, self.lawyer.city) if part)
        try:
            appointment = services.request_appointment(
                user=self.request.user,
                client=self.client_record,
                advocate=self.lawyer,
                day=data["date"],
                start=data["start_time"],
                end=data["end_time"],
                meeting_mode=data["meeting_mode"],
                venue=venue,
                message=data["message"],
                requirement=data["requirement"],
            )
        except services.BookingError as error:
            form.add_error(None, str(error))
            return self.form_invalid(form)
        messages.success(
            self.request,
            "Your request was sent. The time is reserved for you while "
            f"{self.lawyer.name} responds.",
        )
        return redirect(appointment.get_absolute_url())

    def form_invalid(self, form):
        messages.error(self.request, "The appointment was not booked. Please check the details.")
        return super().form_invalid(form)


# ---------------------------------------------------------------------------
# Lists and detail (all roles, scoped)
# ---------------------------------------------------------------------------


class AppointmentListView(AnyRoleRequiredMixin, ListView):
    template_name = "appointments/appointment_list.html"
    context_object_name = "appointments"
    paginate_by = 20

    TABS = [
        ("upcoming", "Upcoming"),
        ("requests", "Requests"),
        ("today", "Today"),
        ("confirmed", "Confirmed"),
        ("completed", "Completed"),
        ("closed", "Cancelled / Rejected"),
        ("all", "All"),
    ]

    def get_queryset(self):
        services.expire_stale()
        appointments = visible_appointments(self.request.user)
        today = timezone.localdate()
        tab = self.request.GET.get("tab", "upcoming")
        if tab == "upcoming":
            appointments = appointments.filter(
                status__in=Appointment.ACTIVE_STATUSES, date__gte=today
            )
        elif tab == "requests":
            appointments = appointments.filter(
                status__in=[Status.PENDING, Status.RESCHEDULE_REQUESTED]
            )
        elif tab == "today":
            appointments = appointments.filter(date=today).exclude(
                status__in=[Status.CANCELLED, Status.REJECTED, Status.EXPIRED]
            )
        elif tab == "confirmed":
            appointments = appointments.filter(status=Status.CONFIRMED)
        elif tab == "completed":
            appointments = appointments.filter(status=Status.COMPLETED).order_by("-date")
        elif tab == "closed":
            appointments = appointments.filter(
                status__in=[Status.CANCELLED, Status.REJECTED, Status.EXPIRED]
            ).order_by("-date")
        else:
            appointments = appointments.order_by("-date", "-start_time")
        query = self.request.GET.get("q", "").strip()
        if query and get_user_role(self.request.user) == ROLE_ADMIN:
            appointments = appointments.filter(
                Q(client__name__icontains=query) | Q(advocate__name__icontains=query)
            )
        return appointments

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            {
                "tabs": self.TABS,
                "tab": self.request.GET.get("tab", "upcoming"),
                "role": self.role,
                "query": self.request.GET.get("q", "").strip(),
            }
        )
        return context


class AppointmentDetailView(AnyRoleRequiredMixin, DetailView):
    template_name = "appointments/appointment_detail.html"
    context_object_name = "appointment"

    def get_queryset(self):
        return visible_appointments(self.request.user)

    def get_object(self, queryset=None):
        services.expire_stale()
        return super().get_object(queryset)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        appt = self.object
        party = party_of(self.request.user, appt)
        is_future = appt.starts_at > timezone.now()
        context.update(
            {
                "role": self.role,
                "party": party,
                "is_lawyer": party == Appointment.Party.LAWYER,
                "is_client": party == Appointment.Party.CLIENT,
                "can_respond": party == Appointment.Party.LAWYER and appt.status == Status.PENDING,
                "can_reschedule": party is not None
                and appt.status in (Status.PENDING, Status.CONFIRMED)
                and is_future,
                "can_answer_proposal": appt.has_proposal
                and party is not None
                and appt.reschedule_requested_by != party,
                "can_cancel": appt.is_active and (party is not None or self.role == ROLE_ADMIN),
                "can_complete": party == Appointment.Party.LAWYER
                and appt.status == Status.CONFIRMED
                and not is_future,
                "can_open_case": party == Appointment.Party.LAWYER
                and appt.status in (Status.CONFIRMED, Status.COMPLETED)
                and appt.case_id is None,
                "can_message": party is not None
                and appt.status
                in (Status.CONFIRMED, Status.COMPLETED, Status.RESCHEDULE_REQUESTED),
                "show_contact": appt.status
                in (Status.CONFIRMED, Status.COMPLETED, Status.RESCHEDULE_REQUESTED)
                or self.role == ROLE_ADMIN,
            }
        )
        return context


# ---------------------------------------------------------------------------
# Actions (POST only)
# ---------------------------------------------------------------------------


class AppointmentActionView(AnyRoleRequiredMixin, View):
    """Base for POST actions: loads a visible appointment and reports BookingError."""

    http_method_names = ["post"]

    def post(self, request, pk):
        appointment = get_object_or_404(visible_appointments(request.user), pk=pk)
        try:
            self.perform(request, appointment, party_of(request.user, appointment))
        except services.BookingError as error:
            messages.error(request, str(error))
        return redirect(appointment.get_absolute_url())

    def perform(self, request, appointment, party):  # pragma: no cover - overridden
        raise NotImplementedError


class AcceptView(AppointmentActionView):
    def perform(self, request, appointment, party):
        if party != Appointment.Party.LAWYER:
            raise PermissionDenied
        services.accept(appointment, request.user, request.POST.get("note", ""))
        messages.success(request, "Appointment confirmed. The client has been notified.")


class RejectView(AppointmentActionView):
    def perform(self, request, appointment, party):
        if party != Appointment.Party.LAWYER:
            raise PermissionDenied
        services.reject(appointment, request.user, request.POST.get("reason", ""))
        messages.success(request, "Request rejected and the time released.")


class CancelView(AppointmentActionView):
    def perform(self, request, appointment, party):
        is_admin = get_user_role(request.user) == ROLE_ADMIN
        if party is None and not is_admin:
            raise PermissionDenied
        services.cancel(
            appointment, request.user, request.POST.get("reason", ""), by_admin=party is None
        )
        messages.success(request, "Appointment cancelled and the time released.")


class CompleteView(AppointmentActionView):
    def perform(self, request, appointment, party):
        if party != Appointment.Party.LAWYER:
            raise PermissionDenied
        services.complete(appointment, request.user)
        messages.success(request, "Consultation marked as completed.")


class RespondProposalView(AppointmentActionView):
    def perform(self, request, appointment, party):
        if party is None:
            raise PermissionDenied
        accept = request.POST.get("answer") == "accept"
        services.respond_to_proposal(appointment, request.user, party, accept)
        messages.success(
            request,
            "New time accepted." if accept else "Proposal declined; the original time stays.",
        )


class RescheduleView(AnyRoleRequiredMixin, FormView):
    """Client or lawyer proposes another time (GET shows the form)."""

    template_name = "appointments/reschedule.html"
    form_class = RescheduleForm

    def get_appointment(self):
        appointment = get_object_or_404(
            visible_appointments(self.request.user), pk=self.kwargs["pk"]
        )
        party = party_of(self.request.user, appointment)
        if party is None:
            raise PermissionDenied
        return appointment, party

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        appointment, _party = self.get_appointment()
        context["appointment"] = appointment
        context["availability"] = services.upcoming_availability(appointment.advocate, days=14)
        return context

    def get(self, request, *args, **kwargs):
        self.get_appointment()
        return super().get(request, *args, **kwargs)

    def form_valid(self, form):
        appointment, party = self.get_appointment()
        data = form.cleaned_data
        try:
            services.propose_time(
                appointment,
                self.request.user,
                party,
                data["date"],
                data["start_time"],
                data["end_time"],
                data["note"],
            )
        except services.BookingError as error:
            form.add_error(None, str(error))
            return self.form_invalid(form)
        messages.success(
            self.request,
            "Reschedule request sent. The current time stays reserved until it is accepted.",
        )
        return redirect(appointment.get_absolute_url())


class OpenCaseView(AdvocateRequiredMixin, FormView):
    """After an engagement, the lawyer opens (or links) the client's case file."""

    template_name = "appointments/open_case.html"
    form_class = CaseFromAppointmentForm

    def get_appointment(self):
        appointment = get_object_or_404(
            Appointment.objects.select_related("client", "requirement"),
            pk=self.kwargs["pk"],
            advocate=self.advocate,
            status__in=[Status.CONFIRMED, Status.COMPLETED],
        )
        return appointment

    def get_initial(self):
        appointment = self.get_appointment()
        initial = {}
        if appointment.requirement:
            initial["title"] = appointment.requirement.title
            mapping = {
                "Criminal Law": CaseFile.CaseType.CRIMINAL,
                "Family Law": CaseFile.CaseType.FAMILY,
            }
            initial["case_type"] = mapping.get(
                appointment.requirement.category, CaseFile.CaseType.CIVIL
            )
        return initial

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        appointment = self.get_appointment()
        context["appointment"] = appointment
        context["existing_cases"] = CaseFile.objects.filter(
            client=appointment.client, advocate=self.advocate
        )
        return context

    def post(self, request, *args, **kwargs):
        appointment = self.get_appointment()
        if appointment.case_id:
            messages.info(request, "A case is already linked to this appointment.")
            return redirect(appointment.get_absolute_url())
        existing_id = request.POST.get("existing_case", "")
        if existing_id:
            case = get_object_or_404(
                CaseFile, pk=existing_id, client=appointment.client, advocate=self.advocate
            )
            self._link(appointment, case, created=False)
            return redirect(appointment.get_absolute_url())
        return super().post(request, *args, **kwargs)

    def form_valid(self, form):
        appointment = self.get_appointment()
        with transaction.atomic():
            form.instance.client = appointment.client
            form.instance.advocate = self.advocate
            case = form.save()
            self._link(appointment, case, created=True)
        return redirect(appointment.get_absolute_url())

    def _link(self, appointment, case, created):
        appointment.case = case
        appointment.save(update_fields=["case", "updated_at"])
        requirement = appointment.requirement
        if requirement is not None and requirement.case_id is None:
            requirement.case = case
            requirement.status = LegalRequirement.Status.IN_PROGRESS
            requirement.save(update_fields=["case", "status", "updated_at"])
        if created:
            log_activity(
                self.request.user,
                ActivityLog.Action.CASE_REGISTERED,
                obj=case,
                case=case,
                description=f"Case {case.case_number} opened by {self.advocate.name}.",
            )
        notify(
            [user_of(appointment.client)],
            Event.CASE_UPDATED,
            "Case file opened" if created else "Case linked",
            f"Your matter is now tracked as case {case.case_number}.",
            url=reverse("portal:client_case", args=[case.pk]),
            obj=case,
        )
        messages.success(
            self.request,
            f"Case {case.case_number} {'created' if created else 'linked'} "
            f"for {appointment.client.name}.",
        )


# ---------------------------------------------------------------------------
# Lawyer schedule: consultations and court hearings together, clearly labelled
# ---------------------------------------------------------------------------


class LawyerScheduleView(AdvocateRequiredMixin, TemplateView):
    template_name = "appointments/schedule.html"
    DAYS = 21

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        services.expire_stale()
        today = timezone.localdate()
        try:
            start = datetime.date.fromisoformat(self.request.GET.get("from", ""))
        except ValueError:
            start = today
        end = start + datetime.timedelta(days=self.DAYS - 1)
        events = {}
        for appt in Appointment.objects.filter(
            advocate=self.advocate,
            date__range=(start, end),
            status__in=[*Appointment.ACTIVE_STATUSES, Status.COMPLETED],
        ).select_related("client"):
            events.setdefault(appt.date, []).append(
                {
                    "kind": "consultation",
                    "start": appt.start_time,
                    "end": appt.end_time,
                    "title": appt.client.name,
                    "detail": f"{appt.get_meeting_mode_display()} · {appt.get_status_display()}",
                    "url": appt.get_absolute_url(),
                }
            )
        for hearing in Hearing.objects.filter(
            advocate=self.advocate, hearing_date__range=(start, end)
        ).select_related("case"):
            events.setdefault(hearing.hearing_date, []).append(
                {
                    "kind": "hearing",
                    "start": hearing.start_time,
                    "end": hearing.end_time,
                    "title": f"Court hearing · {hearing.case.case_number}",
                    "detail": hearing.courtroom or hearing.case.court_name,
                    "url": reverse("portal:advocate_case", args=[hearing.case_id]),
                }
            )
        days = []
        for offset in range(self.DAYS):
            day = start + datetime.timedelta(days=offset)
            days.append((day, sorted(events.get(day, []), key=lambda e: e["start"])))
        context.update(
            {
                "days": days,
                "today": today,
                "previous": (start - datetime.timedelta(days=self.DAYS)).isoformat(),
                "next": (end + datetime.timedelta(days=1)).isoformat(),
                "start": start,
                "end": end,
            }
        )
        return context
