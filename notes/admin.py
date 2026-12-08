from django.contrib import admin

from .models import CaseNote


@admin.register(CaseNote)
class CaseNoteAdmin(admin.ModelAdmin):
    list_display = ("case", "author", "created_at")
    search_fields = ("body", "case__case_number")
    autocomplete_fields = ("case",)
