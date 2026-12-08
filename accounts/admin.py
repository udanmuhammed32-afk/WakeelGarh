from django.contrib import admin

from .models import UserProfile


@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "role", "advocate", "client", "created_at")
    list_filter = ("role",)
    search_fields = ("user__username", "advocate__name", "client__name")
    raw_id_fields = ("user", "advocate", "client", "created_by")
    readonly_fields = ("created_at",)
