from django.contrib import admin

from .models import Client


@admin.register(Client)
class ClientAdmin(admin.ModelAdmin):
    list_display = ["id", "name", "phone", "email", "created_at"]
    list_display_links = ["id", "name"]
    search_fields = ["name", "phone", "email", "address"]
    list_filter = ["created_at"]
    date_hierarchy = "created_at"
    readonly_fields = ["created_at", "updated_at"]
