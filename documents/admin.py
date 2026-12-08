from django.contrib import admin

from .models import Document


@admin.register(Document)
class DocumentAdmin(admin.ModelAdmin):
    list_display = ("title", "category", "case", "uploaded_by", "uploaded_at")
    list_filter = ("category", "uploaded_at")
    search_fields = ("title", "case__case_number")
    autocomplete_fields = ("case",)
    readonly_fields = ("uploaded_by", "uploaded_at")
