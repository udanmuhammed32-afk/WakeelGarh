from django.contrib import admin

from .models import Advocate


@admin.register(Advocate)
class AdvocateAdmin(admin.ModelAdmin):
    list_display = ["id", "name", "phone", "email", "specialization", "bar_registration_number"]
    list_display_links = ["id", "name"]
    search_fields = ["name", "phone", "email", "bar_registration_number", "specialization"]
    list_filter = ["specialization", "created_at"]
    readonly_fields = ["created_at", "updated_at"]
