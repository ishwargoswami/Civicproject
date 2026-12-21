import uuid
from django.conf import settings
from django.db import models


class AIDecisionLog(models.Model):
    """Privacy-preserving audit trail for AI suggestions (no raw PII stored)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='ai_decision_logs',
    )
    endpoint = models.CharField(max_length=120)
    model_version = models.CharField(max_length=64)
    input_hash = models.CharField(max_length=64, db_index=True)
    output_summary = models.JSONField(default=dict, blank=True)
    accepted = models.BooleanField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'ai_decision_logs'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['endpoint', 'created_at']),
            models.Index(fields=['model_version']),
        ]

    def __str__(self) -> str:
        return f'{self.endpoint} [{self.model_version}] ({str(self.id)[:8]})'
