from django.db import models


class ApprovalTemplate(models.Model):
    name = models.CharField('模板名称', max_length=200)
    is_deleted = models.BooleanField('是否删除', default=False)

    class Meta:
        app_label = 'workflow'
        verbose_name = '审批模板'
        verbose_name_plural = verbose_name

    def __str__(self):
        return self.name


class ApprovalNode(models.Model):
    APPROVAL_TYPE_CHOICES = (
        ('sequential', '顺序审批'),
        ('countersign', '会签'),
        ('or_sign', '或签'),
    )
    AUTO_ACTION_CHOICES = (
        ('approve', '自动通过'),
        ('reject', '自动驳回'),
        ('close', '自动关闭'),
    )

    name = models.CharField('节点名称', max_length=200)
    template = models.ForeignKey(
        ApprovalTemplate,
        on_delete=models.CASCADE,
        related_name='nodes',
        verbose_name='审批模板'
    )
    order = models.IntegerField('排序', default=0)
    approval_type = models.CharField(
        '审批类型', max_length=20,
        choices=APPROVAL_TYPE_CHOICES, default='sequential'
    )
    timeout_hours = models.IntegerField('超时时间(小时)', default=0)
    auto_action_on_timeout = models.CharField(
        '超时自动操作', max_length=20,
        choices=AUTO_ACTION_CHOICES, default='close'
    )
    approvers = models.ManyToManyField(
        'users.User', blank=True,
        related_name='approval_nodes',
        verbose_name='审批人'
    )
    departments = models.ManyToManyField(
        'users.Department', blank=True,
        related_name='approval_nodes',
        verbose_name='审批部门'
    )
    is_deleted = models.BooleanField('是否删除', default=False)

    class Meta:
        app_label = 'workflow'
        verbose_name = '审批节点'
        verbose_name_plural = verbose_name
        ordering = ['order']

    def __str__(self):
        return self.name

    def get_all_approvers(self):
        approvers = list(self.approvers.all())
        for dept in self.departments.all():
            approvers.extend(dept.users.filter(is_active=True))
        return list(set(approvers))

    def get_auto_action_on_timeout_display(self):
        return dict(self.AUTO_ACTION_CHOICES).get(self.auto_action_on_timeout, '')
