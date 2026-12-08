from django.views.generic import ListView

from accounts.permissions import StaffRequiredMixin

from .models import ActivityLog


class ActivityListView(StaffRequiredMixin, ListView):
    """Full activity log, newest first."""

    template_name = "activity/activity_list.html"
    context_object_name = "activities"
    paginate_by = 25

    def get_queryset(self):
        activities = ActivityLog.objects.select_related("user", "case").prefetch_related(
            "related_object"
        )
        action = self.request.GET.get("action", "")
        if action in ActivityLog.Action.values:
            activities = activities.filter(action=action)
        return activities

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["actions"] = ActivityLog.Action.choices
        context["selected_action"] = self.request.GET.get("action", "")
        return context
