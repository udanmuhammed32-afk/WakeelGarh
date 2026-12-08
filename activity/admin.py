from django.contrib import admin

from .models import ActivityLog


@admin.register(ActivityLog)
class ActivityLogAdmin(admin.ModelAdmin):
    """Read-only: the log is a record of what happened, so it is never edited by hand."""

    list_display = ("created_at", "action", "description", "user", "case")
    list_filter = ("action", "created_at")
    search_fields = ("description", "object_repr", "user__username")
    date_hierarchy = "created_at"

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
