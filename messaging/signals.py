from django.db import transaction
from django.db.models.signals import post_delete, pre_delete
from django.dispatch import receiver
from django.utils import timezone

from adapters.storage import delete_private_quietly
from reports.models import Report

from .models import ClosedBy, Conversation, ConversationStatus, Message


@receiver(pre_delete, sender=Report)
def close_conversations_of_deleted_report(sender, instance, **kwargs):
    """A deleted report's conversations are closed and kept for the retention
    period (abuse handling); the foreign key is then set to NULL."""
    now = timezone.now()
    Conversation.objects.filter(report=instance).update(report_gone_at=now)
    Conversation.objects.filter(report=instance, status=ConversationStatus.OPEN).update(
        status=ConversationStatus.CLOSED, closed_at=now, closed_by=ClosedBy.SYSTEM
    )


@receiver(post_delete, sender=Message)
def delete_photo_of_deleted_message(sender, instance, **kwargs):
    """A message's photo goes with the message, however the row was deleted
    (retention, the report's owner, a moderator, a data reset). The file is
    removed only once the deletion is committed."""
    name = instance.photo.name
    if name:
        transaction.on_commit(lambda: delete_private_quietly(name))
