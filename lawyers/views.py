import mimetypes

from django.contrib import messages
from django.db import transaction
from django.db.models import Count, Q
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.utils import timezone
from django.views import View
from django.views.generic import DetailView, ListView, TemplateView, UpdateView

from accounts.permissions import (
    ROLE_ADMIN,
    AdvocateRequiredMixin,
    ClientRequiredMixin,
    StaffRequiredMixin,
    advocate_of,
    client_of,
    get_user_role,
)
from activity.models import ActivityLog
from activity.services import log_activity
from advocates.models import Advocate
from appointments.models import Appointment
from appointments.services import upcoming_availability
from notifications.services import Event, notify, notify_admins, user_of
from requirements.models import LegalRequirement

from .forms import (
    AppointmentSettingsForm,
    DaySchedule,
    LawyerProfileForm,
    TimeOffForm,
    VerificationDecisionForm,
)
from .models import FavouriteLawyer, TimeOff, WeeklySchedule


def layout_for(request):
    """Logged-in users keep their sidebar; visitors get the public layout."""
    return "base.html" if get_user_role(request.user) else "public_base.html"


def _requirement_for(request):
    """A ?requirement=<id> of the logged-in client (used to pre-fill bookings)."""
    client = client_of(request.user) if request.user.is_authenticated else None
    req_id = request.GET.get("requirement", "")
    if client and req_id.isdigit():
        return LegalRequirement.objects.filter(pk=req_id, client=client).first()
    return None


# ---------------------------------------------------------------------------
# Public directory
# ---------------------------------------------------------------------------


class LawyerDirectoryView(ListView):
    """Only verified, active lawyers are listed. No ratings or reviews are shown."""

    template_name = "lawyers/directory.html"
    context_object_name = "lawyers"
    paginate_by = 12

    def get_queryset(self):
        lawyers = Advocate.public_queryset().order_by("name")
        params = self.request.GET
        query = params.get("q", "").strip()
        if query:
            lawyers = lawyers.filter(Q(name__icontains=query) | Q(bio__icontains=query))
        specialization = params.get("specialization", "")
        if specialization in Advocate.Specialization.values:
            lawyers = lawyers.filter(specialization=specialization)
        city = params.get("city", "").strip()
        if city:
            lawyers = lawyers.filter(city__icontains=city)
        experience = params.get("experience", "")
        if experience.isdigit():
            lawyers = lawyers.filter(experience_years__gte=int(experience))
        availability = params.get("availability", "")
        if availability == "accepting":
            lawyers = lawyers.filter(accepting_appointments=True)
        elif availability == "week":
            ids = [
                lawyer.pk
                for lawyer in lawyers.filter(accepting_appointments=True)
                if upcoming_availability(lawyer, days=7)
            ]
            lawyers = lawyers.filter(pk__in=ids)
        return lawyers

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        client = client_of(self.request.user) if self.request.user.is_authenticated else None
        context.update(
            {
                "layout": layout_for(self.request),
                "specializations": Advocate.Specialization.values,
                "params": self.request.GET,
                "requirement": _requirement_for(self.request),
                "favourite_ids": set(
                    FavouriteLawyer.objects.filter(client=client).values_list(
                        "advocate_id", flat=True
                    )
                )
                if client
                else set(),
                "is_client": client is not None,
            }
        )
        return context


class LawyerProfileView(DetailView):
    template_name = "lawyers/profile.html"
    context_object_name = "lawyer"

    def get_queryset(self):
        return Advocate.public_queryset()

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        lawyer = self.object
        client = client_of(self.request.user) if self.request.user.is_authenticated else None
        context.update(
            {
                "layout": layout_for(self.request),
                "availability": upcoming_availability(lawyer, days=14)
                if lawyer.accepting_appointments
                else [],
                "schedule": WeeklySchedule.objects.filter(advocate=lawyer),
                "is_client": client is not None,
                "is_favourite": bool(
                    client
                    and FavouriteLawyer.objects.filter(client=client, advocate=lawyer).exists()
                ),
                "requirement": _requirement_for(self.request),
            }
        )
        return context


class LawyerPhotoView(View):
    """Profile photos of verified lawyers are public; others only for staff or the lawyer."""

    def get(self, request, pk):
        lawyer = get_object_or_404(Advocate, pk=pk)
        allowed = (
            Advocate.public_queryset().filter(pk=pk).exists()
            or get_user_role(request.user) == ROLE_ADMIN
            or advocate_of(request.user) == lawyer
        )
        if not allowed or not lawyer.photo:
            raise Http404
        try:
            handle = lawyer.photo.open("rb")
        except (FileNotFoundError, OSError, ValueError) as exc:
            raise Http404 from exc
        content_type = mimetypes.guess_type(lawyer.photo.name)[0] or "application/octet-stream"
        if not content_type.startswith("image/"):
            raise Http404
        response = FileResponse(handle, content_type=content_type)
        response["Cache-Control"] = "private, max-age=3600"
        return response


# ---------------------------------------------------------------------------
# Client favourites
# ---------------------------------------------------------------------------


class FavouriteToggleView(ClientRequiredMixin, View):
    http_method_names = ["post"]

    def post(self, request, pk):
        lawyer = get_object_or_404(Advocate.public_queryset(), pk=pk)
        favourite, created = FavouriteLawyer.objects.get_or_create(
            client=self.client_record, advocate=lawyer
        )
        if created:
            messages.success(request, f"{lawyer.name} was saved to your lawyers.")
        else:
            favourite.delete()
            messages.info(request, f"{lawyer.name} was removed from your saved lawyers.")
        next_url = request.POST.get("next", "")
        if next_url.startswith("/") and not next_url.startswith("//"):
            return redirect(next_url)
        return redirect("lawyers:profile", pk=lawyer.pk)


class SavedLawyersView(ClientRequiredMixin, ListView):
    template_name = "lawyers/saved.html"
    context_object_name = "favourites"

    def get_queryset(self):
        return FavouriteLawyer.objects.filter(client=self.client_record).select_related("advocate")


# ---------------------------------------------------------------------------
# Lawyer: own profile and availability
# ---------------------------------------------------------------------------


class LawyerProfileEditView(AdvocateRequiredMixin, UpdateView):
    form_class = LawyerProfileForm
    template_name = "lawyers/profile_form.html"

    def get_object(self, queryset=None):
        return self.advocate

    def form_valid(self, form):
        resubmitted = form.instance.verification_status == Advocate.Verification.REJECTED
        if resubmitted:
            form.instance.verification_status = Advocate.Verification.PENDING
            form.instance.verification_note = ""
        lawyer = form.save()
        user = self.request.user
        if lawyer.email and user.email != lawyer.email:
            user.email = lawyer.email
            user.save(update_fields=["email"])
        if resubmitted:
            notify_admins(
                Event.LAWYER_REGISTERED,
                "Lawyer profile resubmitted",
                f"{lawyer.name} updated their profile for verification.",
                url=reverse("lawyers:review", args=[lawyer.pk]),
                obj=lawyer,
            )
            messages.success(self.request, "Profile updated and resubmitted for verification.")
        else:
            messages.success(self.request, "Your profile was updated.")
        return redirect("portal:advocate_dashboard")


class AvailabilityView(AdvocateRequiredMixin, TemplateView):
    """Working days/hours, breaks, appointment length, blocked dates and times."""

    template_name = "lawyers/availability.html"

    def day_forms(self, data=None):
        existing = {
            row.weekday: row for row in WeeklySchedule.objects.filter(advocate=self.advocate)
        }
        forms = []
        for weekday in range(7):
            row = existing.get(weekday)
            initial = (
                {
                    "working": True,
                    "start_time": row.start_time,
                    "end_time": row.end_time,
                    "break_start": row.break_start,
                    "break_end": row.break_end,
                }
                if row
                else {"working": False}
            )
            forms.append(DaySchedule(data, prefix=f"d{weekday}", weekday=weekday, initial=initial))
        return forms

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        today = timezone.localdate()
        context.setdefault("day_forms", self.day_forms())
        context.setdefault("settings_form", AppointmentSettingsForm(instance=self.advocate))
        context.setdefault("time_off_form", TimeOffForm())
        context.update(
            {
                "advocate": self.advocate,
                "time_off": TimeOff.objects.filter(advocate=self.advocate, date__gte=today),
                "booked": Appointment.objects.filter(
                    advocate=self.advocate,
                    status=Appointment.Status.CONFIRMED,
                    date__gte=today,
                ).select_related("client")[:10],
                "pending": Appointment.objects.filter(
                    advocate=self.advocate,
                    status__in=[
                        Appointment.Status.PENDING,
                        Appointment.Status.RESCHEDULE_REQUESTED,
                    ],
                    date__gte=today,
                ).select_related("client")[:10],
                "preview": upcoming_availability(self.advocate, days=7),
            }
        )
        return context

    def post(self, request):
        day_forms = self.day_forms(request.POST)
        settings_form = AppointmentSettingsForm(request.POST, instance=self.advocate)
        if all(form.is_valid() for form in day_forms) and settings_form.is_valid():
            with transaction.atomic():
                settings_form.save()
                for form in day_forms:
                    data = form.cleaned_data
                    if data.get("working"):
                        WeeklySchedule.objects.update_or_create(
                            advocate=self.advocate,
                            weekday=form.weekday,
                            defaults={
                                "start_time": data["start_time"],
                                "end_time": data["end_time"],
                                "break_start": data.get("break_start"),
                                "break_end": data.get("break_end"),
                            },
                        )
                    else:
                        WeeklySchedule.objects.filter(
                            advocate=self.advocate, weekday=form.weekday
                        ).delete()
            messages.success(
                request,
                "Availability saved. Existing appointments are kept; "
                "new bookings follow the new hours.",
            )
            return redirect("lawyers:availability")
        messages.error(request, "Please correct the errors below.")
        return self.render_to_response(
            self.get_context_data(day_forms=day_forms, settings_form=settings_form)
        )


class TimeOffAddView(AdvocateRequiredMixin, View):
    http_method_names = ["post"]

    def post(self, request):
        form = TimeOffForm(request.POST)
        form.instance.advocate = self.advocate
        if form.is_valid():
            block = form.save()
            clashes = Appointment.objects.filter(
                advocate=self.advocate, date=block.date, status__in=Appointment.ACTIVE_STATUSES
            )
            if not block.is_full_day:
                clashes = clashes.filter(
                    start_time__lt=block.end_time, end_time__gt=block.start_time
                )
            messages.success(request, f"Blocked {block}.")
            if clashes.exists():
                messages.warning(
                    request,
                    f"You still have {clashes.count()} active appointment(s) in this period. "
                    "Reschedule or cancel them from Appointments.",
                )
        else:
            errors = "; ".join(e for field in form.errors.values() for e in field)
            messages.error(request, f"Time not blocked: {errors}")
        return redirect(reverse("lawyers:availability") + "#time-off")


class TimeOffDeleteView(AdvocateRequiredMixin, View):
    http_method_names = ["post"]

    def post(self, request, pk):
        block = get_object_or_404(TimeOff, pk=pk, advocate=self.advocate)
        block.delete()
        messages.success(request, "Blocked time removed.")
        return redirect(reverse("lawyers:availability") + "#time-off")


# ---------------------------------------------------------------------------
# Super Admin: lawyer verification
# ---------------------------------------------------------------------------


class VerificationListView(StaffRequiredMixin, ListView):
    template_name = "lawyers/verification_list.html"
    context_object_name = "lawyers"
    paginate_by = 20

    def get_queryset(self):
        lawyers = Advocate.objects.filter(user_profile__isnull=False).select_related(
            "user_profile__user"
        )
        status = self.request.GET.get("status", Advocate.Verification.PENDING)
        if status in Advocate.Verification.values:
            lawyers = lawyers.filter(verification_status=status)
        query = self.request.GET.get("q", "").strip()
        if query:
            lawyers = lawyers.filter(
                Q(name__icontains=query) | Q(bar_registration_number__icontains=query)
            )
        return lawyers.order_by("created_at")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        counts = dict(
            Advocate.objects.filter(user_profile__isnull=False)
            .values_list("verification_status")
            .annotate(total=Count("id"))
        )
        context.update(
            {
                "counts": counts,
                "statuses": Advocate.Verification.choices,
                "selected_status": self.request.GET.get("status", Advocate.Verification.PENDING),
                "query": self.request.GET.get("q", "").strip(),
            }
        )
        return context


class VerificationReviewView(StaffRequiredMixin, DetailView):
    model = Advocate
    template_name = "lawyers/verification_review.html"
    context_object_name = "lawyer"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["form"] = VerificationDecisionForm()
        context["login"] = self.object.login_user
        return context


class VerificationDecisionView(StaffRequiredMixin, View):
    http_method_names = ["post"]

    def post(self, request, pk):
        lawyer = get_object_or_404(Advocate, pk=pk)
        form = VerificationDecisionForm(request.POST)
        if not form.is_valid():
            messages.error(request, " ".join(form.non_field_errors()) or "Choose a decision.")
            return redirect("lawyers:review", pk=pk)
        note = form.cleaned_data["note"].strip()
        if form.cleaned_data["decision"] == "verify":
            lawyer.verification_status = Advocate.Verification.VERIFIED
            lawyer.verified_at = timezone.now()
            action, title = ActivityLog.Action.LAWYER_VERIFIED, "Your profile is verified"
            message = "Clients can now find and book you on WakeelGarh."
        else:
            lawyer.verification_status = Advocate.Verification.REJECTED
            lawyer.verified_at = None
            action, title = ActivityLog.Action.LAWYER_REJECTED, "Verification not approved"
            message = "Please review the note on your dashboard and update your profile."
        lawyer.verification_note = note
        lawyer.save(
            update_fields=["verification_status", "verified_at", "verification_note", "updated_at"]
        )
        log_activity(
            request.user,
            action,
            obj=lawyer,
            description=f"{lawyer.name}: {lawyer.get_verification_status_display()}.",
        )
        notify(
            [user_of(lawyer)],
            Event.LAWYER_VERIFICATION,
            title,
            message,
            url=reverse("portal:advocate_dashboard"),
            obj=lawyer,
        )
        messages.success(
            request, f"{lawyer.name} is now {lawyer.get_verification_status_display()}."
        )
        return redirect("lawyers:verification")


class VerificationDocumentView(StaffRequiredMixin, View):
    def get(self, request, pk):
        lawyer = get_object_or_404(Advocate, pk=pk)
        if not lawyer.verification_document:
            raise Http404
        try:
            handle = lawyer.verification_document.open("rb")
        except (FileNotFoundError, OSError, ValueError) as exc:
            raise Http404 from exc
        filename = lawyer.verification_document.name.rsplit("/", 1)[-1]
        return FileResponse(handle, as_attachment=True, filename=filename)
