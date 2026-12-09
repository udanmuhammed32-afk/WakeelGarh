from django.contrib import admin

from .models import Appointment


@admin.register(Appointment)
class AppointmentAdmin(admin.ModelAdmin):
    list_display = ("client", "advocate", "date", "start_time", "end_time", "status")
    list_filter = ("status", "meeting_mode")
    search_fields = ("client__name", "advocate__name")
    raw_id_fields = ("client", "advocate", "requirement", "case", "cancelled_by", "created_by")
    date_hierarchy = "date"
