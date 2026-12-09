"""Private messages between a client and a lawyer they have engaged.

A conversation exists for one (client, lawyer) pair. Messages may only be sent
while an engagement exists: a confirmed/completed consultation or a shared case.
"""

from django.conf import settings
from django.db import models


class Conversation(models.Model):
    client = models.ForeignKey(
        "clients.Client", on_delete=models.PROTECT, related_name="conversations"
    )
    advocate = models.ForeignKey(
        "advocates.Advocate", on_delete=models.PROTECT, related_name="conversations"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["client", "advocate"], name="unique_client_advocate_conversation"
            )
        ]

    def __str__(self):
        return f"{self.client} ↔ {self.advocate}"


class Message(models.Model):
    conversation = models.ForeignKey(
        Conversation, on_delete=models.CASCADE, related_name="messages"
    )
    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="sent_messages"
    )
    body = models.TextField(max_length=2000)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["created_at"]

    def __str__(self):
        return f"Message from {self.sender} at {self.created_at:%Y-%m-%d %H:%M}"
