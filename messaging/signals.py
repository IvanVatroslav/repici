from django.db.models.signals import pre_delete
from django.dispatch import receiver
from django.utils import timezone

from reports.models import Report

from .models import ClosedBy, Conversation, ConversationStatus


@receiver(pre_delete, sender=Report)
def close_conversations_of_deleted_report(sender, instance, **kwargs):
    """A deleted report's conversations are closed and kept for the retention
    period (abuse handling); the foreign key is then set to NULL."""
    now = timezone.now()
    Conversation.objects.filter(report=instance).update(report_gone_at=now)
    Conversation.objects.filter(report=instance, status=ConversationStatus.OPEN).update(
        status=ConversationStatus.CLOSED, closed_at=now, closed_by=ClosedBy.SYSTEM
    )
