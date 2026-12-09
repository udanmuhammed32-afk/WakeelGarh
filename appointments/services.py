"""
Booking rules for consultation appointments (one place, used by every view).

Overlap rule (same lawyer, same date):

    existing_start < requested_end  AND  existing_end > requested_start

so 08:00–09:00 blocks 08:00–09:00 and 08:30–09:30, while 09:00–10:00 is allowed.

What reserves a lawyer's time:
- active appointments (Pending, Confirmed, Reschedule Requested) — including the
  *proposed* time of a reschedule request, while the original time stays reserved;
- court hearings (hearings.Hearing) of the same lawyer;
- the lawyer's blocked times / unavailable dates, breaks and working hours.

Concurrency: every write runs inside ``transaction.atomic()``.
- SQLite (this project): settings use ``"transaction_mode": "IMMEDIATE"``, so a
  booking transaction takes SQLite's single write lock *before* it reads the
  existing bookings. Two simultaneous requests are therefore processed one after
  the other; the second sees the first and is rejected. SQLite has no exclusion
  constraint — the partial unique index on (lawyer, date, start time) is the only
  database-level guard, and it only catches identical start times.
- PostgreSQL (future): ``select_for_update()`` on the lawyer row below gives a
  per-lawyer lock, and an ExclusionConstraint on a tsrange could be added.
"""

import datetime

from django.db import IntegrityError, OperationalError, transaction
from django.db.models import Q
from django.urls import reverse
from django.utils import timezone

from activity.models import ActivityLog
from activity.services import log_activity
from advocates.models import Advocate
from hearings.models import Hearing
from lawyers.models import TimeOff, WeeklySchedule
from notifications.services import Event, notify, notify_admins, user_of
from requirements.models import LegalRequirement

from .models import Appointment

Status = Appointment.Status


class BookingError(Exception):
    """A booking rule was broken. The message is safe to show to the user."""


# ---------------------------------------------------------------------------
# Small time helpers
# ---------------------------------------------------------------------------


def _minutes(t):
    return t.hour * 60 + t.minute


def _time(minutes):
    return datetime.time(minutes // 60, minutes % 60)


def _overlaps(start_a, end_a, start_b, end_b):
    return start_a < end_b and end_a > start_b


def describe(day, start, end):
    return f"{day:%a %d %b %Y}, {start:%I:%M %p} – {end:%I:%M %p}"


# ---------------------------------------------------------------------------
# Expiry of unanswered requests (releases their time)
# ---------------------------------------------------------------------------


def expire_stale(now=None):
    """Mark unanswered pending requests as Expired and drop lapsed reschedule proposals."""
    now = now or timezone.now()
    expired = list(
        Appointment.objects.filter(status=Status.PENDING, expires_at__lte=now).select_related(
            "client", "advocate"
        )
    )
    for appointment in expired:
        appointment.status = Status.EXPIRED
        appointment.save(update_fields=["status", "updated_at"])
        _reset_requirement(appointment)
        notify(
            [user_of(appointment.client)],
            Event.APPOINTMENT_CANCELLED,
            "Appointment request expired",
            f"{appointment.advocate.name} did not respond in time. The time was released.",
            url=reverse("appointments:detail", args=[appointment.pk]),
            obj=appointment,
        )
    today = timezone.localdate()
    lapsed = Appointment.objects.filter(status=Status.RESCHEDULE_REQUESTED, proposed_date__lt=today)
    for appointment in lapsed:
        _clear_proposal(appointment, appointment.status_before_reschedule or Status.PENDING)
        appointment.save()
    return len(expired)


# ---------------------------------------------------------------------------
# Availability
# ---------------------------------------------------------------------------


def busy_intervals(advocate, day, exclude_id=None):
    """(start_minute, end_minute, label) intervals when the lawyer is not free on `day`."""
    now = timezone.now()
    busy = []
    appointments = (
        Appointment.objects.filter(advocate=advocate, status__in=Appointment.ACTIVE_STATUSES)
        .filter(Q(date=day) | Q(proposed_date=day))
        .exclude(status=Status.PENDING, expires_at__lte=now)
    )
    if exclude_id:
        appointments = appointments.exclude(pk=exclude_id)
    for appt in appointments:
        if appt.date == day:
            busy.append((_minutes(appt.start_time), _minutes(appt.end_time), "appointment"))
        if appt.status == Status.RESCHEDULE_REQUESTED and appt.proposed_date == day:
            busy.append((_minutes(appt.proposed_start), _minutes(appt.proposed_end), "appointment"))
    for hearing in Hearing.objects.filter(advocate=advocate, hearing_date=day):
        busy.append((_minutes(hearing.start_time), _minutes(hearing.end_time), "court hearing"))
    for block in TimeOff.objects.filter(advocate=advocate, date=day):
        if block.is_full_day:
            busy.append((0, 24 * 60, "unavailable date"))
        else:
            busy.append((_minutes(block.start_time), _minutes(block.end_time), "blocked time"))
    return busy


def schedule_for(advocate, day):
    return WeeklySchedule.objects.filter(advocate=advocate, weekday=day.weekday()).first()


def available_slots(advocate, day, now=None):
    """Free slots of the lawyer's appointment length on `day` (list of (start, end) times)."""
    now = now or timezone.localtime()
    schedule = schedule_for(advocate, day)
    if schedule is None or day < now.date():
        return []
    length = advocate.appointment_minutes or 60
    busy = busy_intervals(advocate, day)
    if schedule.break_start and schedule.break_end:
        busy.append((_minutes(schedule.break_start), _minutes(schedule.break_end), "break"))
    earliest = _minutes(now.time()) + 1 if day == now.date() else 0
    slots = []
    start = _minutes(schedule.start_time)
    end_of_day = _minutes(schedule.end_time)
    while start + length <= end_of_day:
        end = start + length
        if start >= earliest and not any(_overlaps(start, end, b, e) for b, e, _ in busy):
            slots.append((_time(start), _time(end)))
        start += length
    return slots


def upcoming_availability(advocate, days=14):
    """[(date, [slots])] for the next `days` days that have at least one free slot."""
    today = timezone.localdate()
    result = []
    for offset in range(days):
        day = today + datetime.timedelta(days=offset)
        slots = available_slots(advocate, day)
        if slots:
            result.append((day, slots))
    return result


def check_time(advocate, day, start, end, exclude_id=None):
    """Raise BookingError if the lawyer cannot take an appointment at this time."""
    if start is None or end is None or day is None:
        raise BookingError("Choose a date, a start time and an end time.")
    if end <= start:
        raise BookingError("The end time must be later than the start time.")
    if Appointment.aware(day, start) <= timezone.now():
        raise BookingError("You cannot book an appointment in the past.")
    schedule = schedule_for(advocate, day)
    if schedule is None:
        raise BookingError(f"{advocate.name} does not work on {day:%A}s.")
    if start < schedule.start_time or end > schedule.end_time:
        raise BookingError(
            f"{advocate.name} works from {schedule.start_time:%I:%M %p} to "
            f"{schedule.end_time:%I:%M %p} on {day:%A}s."
        )
    s, e = _minutes(start), _minutes(end)
    if schedule.break_start and _overlaps(
        s, e, _minutes(schedule.break_start), _minutes(schedule.break_end)
    ):
        raise BookingError("This time overlaps the lawyer's break.")
    for b_start, b_end, label in busy_intervals(advocate, day, exclude_id=exclude_id):
        if _overlaps(s, e, b_start, b_end):
            if label == "appointment":
                raise BookingError(
                    "This time is already reserved by another appointment. "
                    "Please choose a different slot."
                )
            raise BookingError(f"The lawyer is not available at this time ({label}).")


# ---------------------------------------------------------------------------
# Locking
# ---------------------------------------------------------------------------


def _lock_lawyer(advocate):
    """Row lock on PostgreSQL; on SQLite the IMMEDIATE transaction already serialises writers."""
    return Advocate.objects.select_for_update().get(pk=advocate.pk)


def _run_locked(func):
    """Run `func` in one transaction; turn database lock time-outs into a friendly error."""
    try:
        with transaction.atomic():
            return func()
    except OperationalError as exc:
        if "locked" in str(exc).lower():
            raise BookingError("The system is busy. Please try again in a moment.") from exc
        raise


# ---------------------------------------------------------------------------
# Workflow
# ---------------------------------------------------------------------------


def request_appointment(
    *, user, client, advocate, day, start, end, meeting_mode, venue="", message="", requirement=None
):
    """Client books a lawyer. The time is reserved immediately as Pending."""

    def book():
        lawyer = _lock_lawyer(advocate)
        expire_stale()
        if not lawyer.is_bookable:
            raise BookingError("This lawyer is not accepting bookings at the moment.")
        if requirement is not None and requirement.client_id != client.pk:
            raise BookingError("Choose one of your own legal requirements.")
        if Appointment.objects.filter(
            client=client,
            advocate=lawyer,
            date=day,
            start_time=start,
            status__in=Appointment.ACTIVE_STATUSES,
        ).exists():
            raise BookingError("You have already requested this time with this lawyer.")
        check_time(lawyer, day, start, end)
        starts_at = Appointment.aware(day, start)
        appointment = Appointment(
            client=client,
            advocate=lawyer,
            requirement=requirement,
            date=day,
            start_time=start,
            end_time=end,
            meeting_mode=meeting_mode,
            venue=venue.strip(),
            message=message.strip(),
            status=Status.PENDING,
            expires_at=min(
                timezone.now() + datetime.timedelta(hours=Appointment.PENDING_RESPONSE_HOURS),
                starts_at,
            ),
            created_by=user,
        )
        try:
            with transaction.atomic():
                appointment.save()
        except IntegrityError as exc:  # identical start time saved by a parallel request
            raise BookingError(
                "This time was just reserved by someone else. Please choose another slot."
            ) from exc
        if requirement is not None:
            requirement.selected_advocate = lawyer
            if requirement.status in (
                LegalRequirement.Status.SUBMITTED,
                LegalRequirement.Status.LAWYER_SELECTED,
            ):
                requirement.status = LegalRequirement.Status.APPOINTMENT_PENDING
            requirement.save(update_fields=["selected_advocate", "status", "updated_at"])
        # Log and notify inside the same transaction: all of it is saved, or none of it.
        when = describe(day, start, end)
        url = reverse("appointments:detail", args=[appointment.pk])
        log_activity(
            user,
            ActivityLog.Action.APPOINTMENT_REQUESTED,
            obj=appointment,
            description=f"{client.name} requested an appointment with {advocate.name} ({when}).",
        )
        notify(
            [user_of(advocate)],
            Event.APPOINTMENT_REQUESTED,
            "New appointment request",
            f"{client.name} requested {when}.",
            url=url,
            obj=appointment,
        )
        notify_admins(
            Event.APPOINTMENT_REQUESTED,
            "New appointment request",
            f"{client.name} → {advocate.name}, {when}.",
            url=url,
            obj=appointment,
        )
        return appointment

    return _run_locked(book)


def _reload_locked(appointment):
    _lock_lawyer(appointment.advocate)
    expire_stale()
    return Appointment.objects.select_related("client", "advocate", "requirement").get(
        pk=appointment.pk
    )


def _reset_requirement(appointment):
    """When an appointment ends without engagement, re-open its requirement."""
    requirement = appointment.requirement
    if requirement is None or requirement.status != LegalRequirement.Status.APPOINTMENT_PENDING:
        return
    still_active = requirement.appointments.filter(status__in=Appointment.ACTIVE_STATUSES).exclude(
        pk=appointment.pk
    )
    if not still_active.exists():
        requirement.status = LegalRequirement.Status.SUBMITTED
        requirement.selected_advocate = None
        requirement.save(update_fields=["status", "selected_advocate", "updated_at"])


def _clear_proposal(appointment, status):
    appointment.status = status
    appointment.proposed_date = None
    appointment.proposed_start = None
    appointment.proposed_end = None
    appointment.reschedule_requested_by = ""
    appointment.status_before_reschedule = ""


def _announce(appointment, recipients, event, title, message):
    url = reverse("appointments:detail", args=[appointment.pk])
    notify(recipients, event, title, message, url=url, obj=appointment)
    notify_admins(
        event,
        title,
        f"{appointment.client.name} / {appointment.advocate.name}: {message}",
        url=url,
        obj=appointment,
    )


def accept(appointment, user, note=""):
    """Lawyer confirms a pending request."""

    def run():
        appt = _reload_locked(appointment)
        if appt.status != Status.PENDING:
            raise BookingError("Only pending requests can be accepted.")
        # The time was reserved, but a hearing or block may have been added since.
        check_time(appt.advocate, appt.date, appt.start_time, appt.end_time, exclude_id=appt.pk)
        appt.status = Status.CONFIRMED
        appt.response_note = note.strip()
        appt.responded_at = timezone.now()
        appt.save()
        if (
            appt.requirement
            and appt.requirement.status == LegalRequirement.Status.APPOINTMENT_PENDING
        ):
            appt.requirement.status = LegalRequirement.Status.LAWYER_SELECTED
            appt.requirement.save(update_fields=["status", "updated_at"])
        return appt

    appt = _run_locked(run)
    log_activity(
        user,
        ActivityLog.Action.APPOINTMENT_CONFIRMED,
        obj=appt,
        description=f"{appt.advocate.name} confirmed the appointment with {appt.client.name}.",
    )
    _announce(
        appt,
        [user_of(appt.client)],
        Event.APPOINTMENT_ACCEPTED,
        "Appointment confirmed",
        f"{appt.advocate.name} confirmed {describe(appt.date, appt.start_time, appt.end_time)}.",
    )
    return appt


def reject(appointment, user, reason):
    """Lawyer declines a pending request; the time is released."""
    if not reason.strip():
        raise BookingError("Please give a reason for rejecting the request.")

    def run():
        appt = _reload_locked(appointment)
        if appt.status != Status.PENDING:
            raise BookingError("Only pending requests can be rejected.")
        appt.status = Status.REJECTED
        appt.response_note = reason.strip()
        appt.responded_at = timezone.now()
        appt.save()
        _reset_requirement(appt)
        return appt

    appt = _run_locked(run)
    log_activity(
        user,
        ActivityLog.Action.APPOINTMENT_REJECTED,
        obj=appt,
        description=f"{appt.advocate.name} rejected the request from {appt.client.name}.",
    )
    _announce(
        appt,
        [user_of(appt.client)],
        Event.APPOINTMENT_REJECTED,
        "Appointment request declined",
        f"{appt.advocate.name} could not take "
        f"{describe(appt.date, appt.start_time, appt.end_time)}.",
    )
    return appt


def propose_time(appointment, user, party, day, start, end, note=""):
    """Client or lawyer asks to move a pending/confirmed appointment.

    The original time stays reserved until the other party accepts the new one.
    """

    def run():
        appt = _reload_locked(appointment)
        if appt.status not in (Status.PENDING, Status.CONFIRMED):
            raise BookingError("Only pending or confirmed appointments can be rescheduled.")
        if (day, start) == (appt.date, appt.start_time):
            raise BookingError("Choose a different time from the current one.")
        check_time(appt.advocate, day, start, end, exclude_id=appt.pk)
        appt.status_before_reschedule = appt.status
        appt.status = Status.RESCHEDULE_REQUESTED
        appt.proposed_date, appt.proposed_start, appt.proposed_end = day, start, end
        appt.reschedule_requested_by = party
        appt.reschedule_note = note.strip()
        appt.save()
        return appt

    appt = _run_locked(run)
    when = describe(day, start, end)
    if party == Appointment.Party.CLIENT:
        recipients, who = [user_of(appt.advocate)], appt.client.name
    else:
        recipients, who = [user_of(appt.client)], appt.advocate.name
    _announce(
        appt,
        recipients,
        Event.RESCHEDULE_REQUESTED,
        "Reschedule requested",
        f"{who} proposed {when}.",
    )
    return appt


def respond_to_proposal(appointment, user, party, accept_proposal):
    """The other party accepts (move to the new time, Confirmed) or declines (keep the old time)."""

    def run():
        appt = _reload_locked(appointment)
        if not appt.has_proposal:
            raise BookingError("There is no reschedule request to respond to.")
        if appt.reschedule_requested_by == party:
            raise BookingError("The other party must respond to this reschedule request.")
        if accept_proposal:
            day, start, end = appt.proposed_date, appt.proposed_start, appt.proposed_end
            check_time(appt.advocate, day, start, end, exclude_id=appt.pk)
            appt.date, appt.start_time, appt.end_time = day, start, end
            _clear_proposal(appt, Status.CONFIRMED)
            appt.responded_at = timezone.now()
            appt.expires_at = None
        else:
            _clear_proposal(appt, appt.status_before_reschedule or Status.PENDING)
        try:
            with transaction.atomic():
                appt.save()
        except IntegrityError as exc:
            raise BookingError("That time is no longer available.") from exc
        return appt

    appt = _run_locked(run)
    result = "accepted" if accept_proposal else "declined"
    if accept_proposal:
        log_activity(
            user,
            ActivityLog.Action.APPOINTMENT_RESCHEDULED,
            obj=appt,
            description="Appointment moved to "
            f"{describe(appt.date, appt.start_time, appt.end_time)}.",
        )
    other = user_of(appt.client) if party == Appointment.Party.LAWYER else user_of(appt.advocate)
    _announce(
        appt,
        [other],
        Event.RESCHEDULE_RESPONSE,
        f"Reschedule {result}",
        f"Current time: {describe(appt.date, appt.start_time, appt.end_time)}.",
    )
    return appt


def cancel(appointment, user, reason, by_admin=False):
    """Client, lawyer or Super Admin cancels; the time is released."""
    if by_admin and not reason.strip():
        raise BookingError("Please record a reason for cancelling this booking.")

    def run():
        appt = _reload_locked(appointment)
        if appt.status not in Appointment.ACTIVE_STATUSES:
            raise BookingError("This appointment is no longer active.")
        appt.status = Status.CANCELLED
        appt.cancellation_reason = reason.strip()
        appt.cancelled_by = user
        appt.proposed_date = appt.proposed_start = appt.proposed_end = None
        appt.save()
        _reset_requirement(appt)
        return appt

    appt = _run_locked(run)
    log_activity(
        user,
        ActivityLog.Action.APPOINTMENT_CANCELLED,
        obj=appt,
        description=f"Appointment {describe(appt.date, appt.start_time, appt.end_time)} cancelled.",
    )
    recipients = [user_of(appt.client), user_of(appt.advocate)]
    recipients = [r for r in recipients if r is not None and r.pk != user.pk]
    _announce(
        appt,
        recipients,
        Event.APPOINTMENT_CANCELLED,
        "Appointment cancelled",
        f"{describe(appt.date, appt.start_time, appt.end_time)} was cancelled.",
    )
    return appt


def complete(appointment, user):
    """Lawyer marks a confirmed consultation as held."""

    def run():
        appt = _reload_locked(appointment)
        if appt.status != Status.CONFIRMED:
            raise BookingError("Only confirmed appointments can be completed.")
        if appt.starts_at > timezone.now():
            raise BookingError("An appointment can only be completed after it has started.")
        appt.status = Status.COMPLETED
        appt.save()
        return appt

    appt = _run_locked(run)
    log_activity(
        user,
        ActivityLog.Action.APPOINTMENT_COMPLETED,
        obj=appt,
        description=f"Consultation with {appt.client.name} completed.",
    )
    notify(
        [user_of(appt.client)],
        Event.APPOINTMENT_COMPLETED,
        "Consultation completed",
        f"Your consultation with {appt.advocate.name} was marked as completed.",
        url=reverse("appointments:detail", args=[appt.pk]),
        obj=appt,
    )
    return appt


def conflict_alerts():
    """Upcoming active appointments that now clash with another engagement (for Super Admin)."""
    today = timezone.localdate()
    alerts = []
    active = Appointment.objects.filter(
        status__in=[Status.PENDING, Status.CONFIRMED], date__gte=today
    ).select_related("advocate", "client")
    for appt in active:
        for b_start, b_end, label in busy_intervals(appt.advocate, appt.date, exclude_id=appt.pk):
            if _overlaps(_minutes(appt.start_time), _minutes(appt.end_time), b_start, b_end):
                alerts.append({"appointment": appt, "reason": label})
                break
    return alerts
