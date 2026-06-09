"""Lightweight stand-ins for the real ``workflow`` Django app.

The real models are far richer; we re-create only the API surface that
``applications`` actually uses (``ApprovalTemplate.nodes``,
``ApprovalNode.get_all_approvers``, ``ApprovalNode.timeout_hours``,
``ApprovalNode.auto_action_on_timeout`` and friends).
"""

from django.db import models


class ApprovalTemplate(models.Model):
    name = models.CharField(max_length=100)
    is_deleted = models.BooleanField(default=False)

    class Meta:
        app_label = 'workflow'

    def __str__(self):
        return self.name


class ApprovalNode(models.Model):
    APPROVAL_TYPE_CHOICES = (
        ('sequential', '顺序'),
        ('countersign', '会签'),
        ('or_sign', '或签'),
    )

    AUTO_ACTION_CHOICES = (
        ('approve', '自动通过'),
        ('reject', '自动驳回'),
        ('close', '自动关闭'),
    )

    template = models.ForeignKey(
        ApprovalTemplate,
        on_delete=models.CASCADE,
        related_name='nodes',
    )
    name = models.CharField(max_length=100)
    order = models.PositiveIntegerField(default=0)
    approval_type = models.CharField(
        max_length=20,
        choices=APPROVAL_TYPE_CHOICES,
        default='sequential',
    )
    timeout_hours = models.PositiveIntegerField(default=0)
    auto_action_on_timeout = models.CharField(
        max_length=20,
        choices=AUTO_ACTION_CHOICES,
        default='close',
    )
    approvers = models.ManyToManyField(
        'users.User',
        blank=True,
        related_name='approval_nodes',
    )
    departments = models.ManyToManyField(
        'users.Department',
        blank=True,
        related_name='approval_nodes',
    )
    is_deleted = models.BooleanField(default=False)

    class Meta:
        app_label = 'workflow'
        ordering = ['order']

    def __str__(self):
        return self.name

    def get_all_approvers(self):
        approvers = list(self.approvers.all())
        for dept in self.departments.all():
            for user in dept.users.all():
                if user not in approvers:
                    approvers.append(user)
        return approvers
