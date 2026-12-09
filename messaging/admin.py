from django.contrib import admin

from .models import Conversation


@admin.register(Conversation)
class ConversationAdmin(admin.ModelAdmin):
    list_display = ("client", "advocate", "updated_at")
    # Message bodies are private between client and lawyer, so they are not shown here.
