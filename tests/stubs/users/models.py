from django.contrib.auth.models import AbstractUser
from django.db import models


class Department(models.Model):
    name = models.CharField('部门名称', max_length=100)
    is_deleted = models.BooleanField('是否删除', default=False)

    class Meta:
        app_label = 'users'
        verbose_name = '部门'
        verbose_name_plural = verbose_name

    def __str__(self):
        return self.name


class User(AbstractUser):
    is_admin = models.BooleanField('是否管理员', default=False)
    is_approver = models.BooleanField('是否审批人', default=False)
    department = models.ForeignKey(
        Department,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='users',
        verbose_name='所属部门'
    )

    class Meta:
        app_label = 'users'
        verbose_name = '用户'
        verbose_name_plural = verbose_name

    def __str__(self):
        return self.username
