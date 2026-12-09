"""Create notifications. Every event in WakeelGarh goes through notify()."""

from django.contrib.auth import get_user_model
from django.contrib.contenttypes.models import ContentType
from django.utils import timezone

from .models import Notification

Event = Notification.Event


def super_admins():
    """Active staff users (Super Admins) receive platform notifications."""
    return get_user_model().objects.filter(is_active=True, is_staff=True)


def notify(recipients, event, title, message="", url="", obj=None):
    """Store one notification per recipient (None/duplicates are skipped)."""
    content_type = ContentType.objects.get_for_model(obj) if obj is not None else None
    seen, rows = set(), []
    for user in recipients:
        if user is None or user.pk in seen:
            continue
        seen.add(user.pk)
        rows.append(
            Notification(
                recipient=user,
                event=event,
                title=title[:150],
                message=message[:300],
                url=url[:300],
                content_type=content_type,
                object_id=obj.pk if obj is not None else None,
            )
        )
    Notification.objects.bulk_create(rows)
    return len(rows)


def notify_admins(event, title, message="", url="", obj=None, exclude=None):
    admins = super_admins()
    if exclude is not None:
        admins = admins.exclude(pk=exclude.pk)
    return notify(admins, event, title, message, url, obj)


def user_of(record):
    """The login (User) linked to a Client or Advocate record, or None."""
    profile = getattr(record, "user_profile", None) if record is not None else None
    if profile is None or not profile.user.is_active:
        return None
    return profile.user


def mark_read(queryset):
    return queryset.filter(is_read=False).update(is_read=True, read_at=timezone.now())
