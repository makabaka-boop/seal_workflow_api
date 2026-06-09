"""Lightweight stand-ins for the real ``users`` Django app.

Only the bits that ``applications`` (the seal workflow app) interacts with
are defined here.
"""

from django.contrib.auth.models import AbstractUser
from django.db import models


class Department(models.Model):
    name = models.CharField(max_length=100)
    is_deleted = models.BooleanField(default=False)

    class Meta:
        app_label = 'users'

    def __str__(self):
        return self.name


class User(AbstractUser):
    department = models.ForeignKey(
        Department,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='users',
    )
    is_admin = models.BooleanField(default=False)
    is_approver = models.BooleanField(default=False)

    class Meta:
        app_label = 'users'
