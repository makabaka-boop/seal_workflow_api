"""Stub for the audit app used by ``applications.views``."""

from django.db import models


class AuditLog(models.Model):
    user = models.ForeignKey(
        'users.User',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='audit_logs',
    )
    model_name = models.CharField(max_length=100, blank=True)
    object_id = models.CharField(max_length=100, blank=True)
    action = models.CharField(max_length=50, blank=True)
    description = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        app_label = 'audit'

    @classmethod
    def log(cls, user=None, model_name='', object_id=None, action='', description=''):
        return cls.objects.create(
            user=user,
            model_name=model_name,
            object_id=str(object_id) if object_id is not None else '',
            action=action,
            description=description,
        )
