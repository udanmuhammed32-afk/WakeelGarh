from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils.timesince import timesince
from django.views import View
from django.views.generic import ListView

from .models import Notification
from .services import mark_read


class OwnNotificationsMixin(LoginRequiredMixin):
    """Every query is limited to the logged-in user's own notifications."""

    def own(self):
        return Notification.objects.filter(recipient=self.request.user)


class NotificationListView(OwnNotificationsMixin, ListView):
    template_name = "notifications/notification_list.html"
    context_object_name = "notifications"
    paginate_by = 20

    def get_queryset(self):
        notifications = self.own()
        if self.request.GET.get("show") == "unread":
            notifications = notifications.filter(is_read=False)
        return notifications

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["show"] = self.request.GET.get("show", "all")
        context["unread_total"] = self.own().filter(is_read=False).count()
        return context


class NotificationOpenView(OwnNotificationsMixin, View):
    """Mark one notification read, then open the page it points to."""

    def get(self, request, pk):
        notification = get_object_or_404(self.own(), pk=pk)
        mark_read(self.own().filter(pk=notification.pk))
        target = notification.url
        if target and url_has_allowed_host_and_scheme(
            target, allowed_hosts={request.get_host()}, require_https=request.is_secure()
        ):
            return redirect(target)
        return redirect("notifications:list")


class NotificationMarkReadView(OwnNotificationsMixin, View):
    http_method_names = ["post"]

    def post(self, request, pk):
        mark_read(self.own().filter(pk=pk))
        return redirect("notifications:list")


class NotificationMarkAllReadView(OwnNotificationsMixin, View):
    http_method_names = ["post"]

    def post(self, request):
        count = mark_read(self.own())
        if request.headers.get("x-requested-with") == "fetch":
            return JsonResponse({"marked": count, "unread_count": 0})
        return redirect("notifications:list")


class NotificationFeedView(OwnNotificationsMixin, View):
    """JSON for the notification bell (polled every few seconds)."""

    LIMIT = 8

    def get(self, request):
        own = self.own()
        items = [
            {
                "id": n.pk,
                "title": n.title,
                "message": n.message,
                "icon": n.icon,
                "is_read": n.is_read,
                "when": timesince(n.created_at).split(",")[0] + " ago",
                "open_url": reverse("notifications:open", args=[n.pk]),
            }
            for n in own[: self.LIMIT]
        ]
        response = JsonResponse({"unread_count": own.filter(is_read=False).count(), "items": items})
        response["Cache-Control"] = "no-store"
        return response
