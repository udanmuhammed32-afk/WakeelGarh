from django.apps import apps
from django.db.models import Q


def has_engagement(client, advocate):
    """True when the client and lawyer have a confirmed/completed consultation or a case."""
    if client is None or advocate is None:
        return False
    Appointment = apps.get_model("appointments", "Appointment")
    CaseFile = apps.get_model("cases", "CaseFile")
    engaged = Appointment.objects.filter(
        client=client,
        advocate=advocate,
        status__in=[
            Appointment.Status.CONFIRMED,
            Appointment.Status.COMPLETED,
            Appointment.Status.RESCHEDULE_REQUESTED,
        ],
    ).exists()
    return engaged or CaseFile.objects.filter(client=client, advocate=advocate).exists()


def unread_for(user, conversations):
    """Number of unread messages for `user` in the given conversations."""
    Message = apps.get_model("messaging", "Message")
    return (
        Message.objects.filter(conversation__in=conversations, read_at__isnull=True)
        .filter(~Q(sender=user))
        .count()
    )
