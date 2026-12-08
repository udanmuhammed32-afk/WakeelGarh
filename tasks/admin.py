from django.contrib import admin

from .models import Task


@admin.register(Task)
class TaskAdmin(admin.ModelAdmin):
    list_display = ("title", "due_date", "priority", "status", "case", "advocate")
    list_filter = ("status", "priority", "due_date")
    search_fields = ("title", "description", "case__case_number")
    autocomplete_fields = ("case", "advocate")
