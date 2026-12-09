from django.contrib import admin

from .models import LegalRequirement


@admin.register(LegalRequirement)
class LegalRequirementAdmin(admin.ModelAdmin):
    list_display = ("reference", "title", "client", "category", "status", "created_at")
    list_filter = ("status", "category")
    search_fields = ("reference", "title", "client__name")
    raw_id_fields = ("client", "selected_advocate", "case")
    readonly_fields = ("reference", "created_at", "updated_at")
