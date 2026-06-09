from django.db import models


class SealType(models.Model):
    name = models.CharField('印章类型名称', max_length=100)
    is_deleted = models.BooleanField('是否删除', default=False)

    class Meta:
        app_label = 'seals'
        verbose_name = '印章类型'
        verbose_name_plural = verbose_name

    def __str__(self):
        return self.name


class Keeper(models.Model):
    user = models.ForeignKey(
        'users.User',
        on_delete=models.CASCADE,
        related_name='keeper_records',
        verbose_name='保管人用户'
    )

    class Meta:
        app_label = 'seals'
        verbose_name = '保管人'
        verbose_name_plural = verbose_name

    def __str__(self):
        return self.user.username


class Seal(models.Model):
    STATUS_CHOICES = (
        ('active', '在库'),
        ('borrowed', '借出'),
        ('disabled', '停用'),
    )

    name = models.CharField('印章名称', max_length=200)
    number = models.CharField('印章编号', max_length=100)
    status = models.CharField('状态', max_length=20, choices=STATUS_CHOICES, default='active')
    approval_template = models.ForeignKey(
        'workflow.ApprovalTemplate',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='seals',
        verbose_name='审批模板'
    )
    keeper = models.ForeignKey(
        Keeper,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='seals',
        verbose_name='保管人'
    )
    department = models.ForeignKey(
        'users.Department',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='seals',
        verbose_name='所属部门'
    )
    seal_type = models.ForeignKey(
        SealType,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='seals',
        verbose_name='印章类型'
    )

    class Meta:
        app_label = 'seals'
        verbose_name = '印章'
        verbose_name_plural = verbose_name

    def __str__(self):
        return self.name


class BorrowReason(models.Model):
    name = models.CharField('借用原因名称', max_length=200)

    class Meta:
        app_label = 'seals'
        verbose_name = '借用原因'
        verbose_name_plural = verbose_name

    def __str__(self):
        return self.name
