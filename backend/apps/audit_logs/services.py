from typing import Optional

from .models import AuditLog


def log_action(user, action: str, obj, changes: Optional[dict] = None):
    """Record a user action on a model instance. Never raises for a missing user."""
    return AuditLog.objects.create(
        user=user if getattr(user, "is_authenticated", False) else None,
        action=action,
        model_name=obj.__class__.__name__,
        object_id=str(obj.pk),
        object_repr=str(obj)[:255],
        changes=changes or {},
    )
