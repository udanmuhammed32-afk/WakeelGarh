from django.contrib import admin

from .models import Hearing


@admin.register(Hearing)
class HearingAdmin(admin.ModelAdmin):
    """Saving here runs the same validation, including the conflict check."""

    list_display = [
        "hearing_date",
        "start_time",
        "end_time",
        "case",
        "case_title",
        "advocate",
        "courtroom",
    ]
    list_display_links = ["hearing_date", "case"]
    list_filter = ["hearing_date", "advocate"]
    search_fields = ["case__case_number", "case__title", "advocate__name", "courtroom", "remarks"]
    list_select_related = ["case", "advocate"]
    autocomplete_fields = ["case", "advocate"]
    ordering = ["-hearing_date", "start_time"]
    date_hierarchy = "hearing_date"
    readonly_fields = ["created_at", "updated_at"]

    @admin.display(description="Case title", ordering="case__title")
    def case_title(self, obj):
        return obj.case.title
