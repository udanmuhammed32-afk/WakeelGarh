"""Inbox and conversation pages. Only the client and the lawyer of a conversation
can open it; the Super Admin does not read private messages."""

from django.contrib import messages
from django.db.models import Count, Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views import View
from django.views.generic import ListView

from accounts.permissions import (
    ROLE_ADVOCATE,
    ROLE_CLIENT,
    RoleRequiredMixin,
    advocate_of,
    client_of,
)
from appointments.models import Appointment
from notifications.services import Event, notify, user_of

from .forms import MessageForm
from .models import Conversation, Message
from .services import has_engagement


def my_conversations(user):
    client, advocate = client_of(user), advocate_of(user)
    if client is not None:
        return Conversation.objects.filter(client=client)
    if advocate is not None:
        return Conversation.objects.filter(advocate=advocate)
    return Conversation.objects.none()


class PartyMixin(RoleRequiredMixin):
    allowed_roles = (ROLE_CLIENT, ROLE_ADVOCATE)


class InboxView(PartyMixin, ListView):
    template_name = "messaging/inbox.html"
    context_object_name = "conversations"

    def get_queryset(self):
        return (
            my_conversations(self.request.user)
            .select_related("client", "advocate")
            .annotate(
                unread=Count(
                    "messages",
                    filter=Q(messages__read_at__isnull=True)
                    & ~Q(messages__sender=self.request.user),
                )
            )
        )


class StartFromAppointmentView(PartyMixin, View):
    """Open (or create) the conversation for a confirmed appointment."""

    def get(self, request, pk):
        user = request.user
        appt = get_object_or_404(
            Appointment.objects.filter(Q(client=client_of(user)) | Q(advocate=advocate_of(user))),
            pk=pk,
        )
        if not has_engagement(appt.client, appt.advocate):
            messages.error(request, "Messaging opens once the appointment is confirmed.")
            return redirect("appointments:detail", appt.pk)
        conversation, _ = Conversation.objects.get_or_create(
            client=appt.client, advocate=appt.advocate
        )
        return redirect("messaging:thread", conversation.pk)


class ThreadView(PartyMixin, View):
    template_name = "messaging/thread.html"

    def get_conversation(self):
        return get_object_or_404(
            my_conversations(self.request.user).select_related("client", "advocate"),
            pk=self.kwargs["pk"],
        )

    def render(self, conversation, form):
        thread = conversation.messages.select_related("sender")
        thread.filter(read_at__isnull=True).exclude(sender=self.request.user).update(
            read_at=timezone.now()
        )
        return render(
            self.request,
            self.template_name,
            {
                "conversation": conversation,
                "thread": thread,
                "form": form,
                "can_send": has_engagement(conversation.client, conversation.advocate),
                "other_name": conversation.advocate.name
                if client_of(self.request.user)
                else conversation.client.name,
            },
        )

    def get(self, request, pk):
        return self.render(self.get_conversation(), MessageForm())

    def post(self, request, pk):
        conversation = self.get_conversation()
        if not has_engagement(conversation.client, conversation.advocate):
            raise Http404("This conversation is closed.")
        form = MessageForm(request.POST)
        if not form.is_valid():
            return self.render(conversation, form)
        Message.objects.create(
            conversation=conversation, sender=request.user, body=form.cleaned_data["body"]
        )
        conversation.save(update_fields=["updated_at"])
        if client_of(request.user):
            recipient, sender_name = user_of(conversation.advocate), conversation.client.name
        else:
            recipient, sender_name = user_of(conversation.client), conversation.advocate.name
        notify(
            [recipient],
            Event.MESSAGE_RECEIVED,
            f"New message from {sender_name}",
            url=reverse("messaging:thread", args=[conversation.pk]),
            obj=conversation,
        )
        return redirect(reverse("messaging:thread", args=[conversation.pk]) + "#latest")
