"""Lightweight stand-ins for the real ``seals`` Django app."""

from django.db import models


class SealType(models.Model):
    name = models.CharField(max_length=100)
    is_deleted = models.BooleanField(default=False)

    class Meta:
        app_label = 'seals'

    def __str__(self):
        return self.name


class Keeper(models.Model):
    user = models.ForeignKey(
        'users.User',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='keeper_records',
    )

    class Meta:
        app_label = 'seals'


class Seal(models.Model):
    STATUS_CHOICES = (
        ('active', '可用'),
        ('borrowed', '借出'),
        ('lost', '遗失'),
    )

    name = models.CharField(max_length=100)
    number = models.CharField(max_length=100, unique=True)
    seal_type = models.ForeignKey(
        SealType,
        on_delete=models.PROTECT,
        related_name='seals',
        null=True,
        blank=True,
    )
    department = models.ForeignKey(
        'users.Department',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='seals',
    )
    keeper = models.ForeignKey(
        Keeper,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='seals',
    )
    approval_template = models.ForeignKey(
        'workflow.ApprovalTemplate',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='seals',
    )
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='active')

    class Meta:
        app_label = 'seals'

    def __str__(self):
        return self.name


class BorrowReason(models.Model):
    name = models.CharField(max_length=100)

    class Meta:
        app_label = 'seals'

    def __str__(self):
        return self.name
