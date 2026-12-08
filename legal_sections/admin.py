from django.contrib import admin
from django.db.models import Count

from .models import CaseLegalSection, LegalAct, LegalSection


@admin.register(LegalAct)
class LegalActAdmin(admin.ModelAdmin):
    list_display = ["name", "short_name", "year", "section_count"]
    search_fields = ["name", "short_name"]
    ordering = ["year", "name"]
    readonly_fields = ["created_at", "updated_at"]

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(_section_count=Count("sections"))

    @admin.display(description="Sections", ordering="_section_count")
    def section_count(self, obj):
        return obj._section_count


@admin.register(LegalSection)
class LegalSectionAdmin(admin.ModelAdmin):
    list_display = ["section_number", "heading", "act", "is_active", "is_verified", "verified_on"]
    list_display_links = ["section_number", "heading"]
    list_filter = ["act", "is_active", "is_verified"]
    search_fields = ["section_number", "heading", "summary", "keywords", "act__short_name"]
    list_select_related = ["act"]
    ordering = ["act__year", "sort_order", "section_number"]
    readonly_fields = ["created_at", "updated_at"]


@admin.register(CaseLegalSection)
class CaseLegalSectionAdmin(admin.ModelAdmin):
    list_display = ["case", "legal_section", "notes", "created_at"]
    list_filter = ["legal_section__act"]
    search_fields = [
        "case__case_number",
        "case__title",
        "legal_section__section_number",
        "legal_section__heading",
    ]
    list_select_related = ["case", "legal_section__act"]
    autocomplete_fields = ["case", "legal_section"]
    ordering = ["-created_at"]
