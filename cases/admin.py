from django.contrib import admin

from .models import CaseFile


@admin.register(CaseFile)
class CaseFileAdmin(admin.ModelAdmin):
    list_display = [
        "case_number",
        "title",
        "client",
        "advocate",
        "case_type",
        "court_name",
        "filing_date",
        "status",
    ]
    list_display_links = ["case_number", "title"]
    list_filter = ["status", "case_type", "filing_date"]
    search_fields = ["case_number", "title", "client__name", "advocate__name", "court_name"]
    list_select_related = ["client", "advocate"]
    autocomplete_fields = ["client", "advocate"]
    ordering = ["-filing_date", "-created_at"]
    date_hierarchy = "filing_date"
    readonly_fields = ["created_at", "updated_at"]
