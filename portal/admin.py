from django.contrib import admin

from .models import ClientUpdate


@admin.register(ClientUpdate)
class ClientUpdateAdmin(admin.ModelAdmin):
    list_display = ("title", "case", "created_by", "created_at")
    search_fields = ("title", "message", "case__case_number")
    raw_id_fields = ("case", "created_by")
