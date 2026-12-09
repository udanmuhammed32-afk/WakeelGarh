from django.contrib import admin

from .models import FavouriteLawyer, TimeOff, WeeklySchedule


@admin.register(WeeklySchedule)
class WeeklyScheduleAdmin(admin.ModelAdmin):
    list_display = ("advocate", "weekday", "start_time", "end_time", "break_start", "break_end")
    list_filter = ("weekday",)
    raw_id_fields = ("advocate",)


@admin.register(TimeOff)
class TimeOffAdmin(admin.ModelAdmin):
    list_display = ("advocate", "date", "start_time", "end_time", "reason")
    raw_id_fields = ("advocate",)


@admin.register(FavouriteLawyer)
class FavouriteLawyerAdmin(admin.ModelAdmin):
    list_display = ("client", "advocate", "created_at")
    raw_id_fields = ("client", "advocate")
