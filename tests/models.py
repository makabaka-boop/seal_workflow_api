from django.db import models
from django.contrib.auth.models import AbstractUser
from django.utils import timezone


class Department(models.Model):
    name = models.CharField('部门名称', max_length=100)
    is_deleted = models.BooleanField('是否删除', default=False)

    class Meta:
        verbose_name = '部门'
        verbose_name_plural = verbose_name

    def __str__(self):
        return self.name


class User(AbstractUser):
    department = models.ForeignKey(Department, on_delete=models.SET_NULL, null=True, blank=True, related_name='users')
    is_admin = models.BooleanField('是否管理员', default=False)
    is_approver = models.BooleanField('是否审批人', default=False)
    is_deleted = models.BooleanField('是否删除', default=False)

    class Meta:
        verbose_name = '用户'
        verbose_name_plural = verbose_name

    def __str__(self):
        return self.username


class SealType(models.Model):
    name = models.CharField('印章类型名称', max_length=100)
    is_deleted = models.BooleanField('是否删除', default=False)

    class Meta:
        verbose_name = '印章类型'
        verbose_name_plural = verbose_name

    def __str__(self):
        return self.name


class Keeper(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='keeper_seals')

    class Meta:
        verbose_name = '保管人'
        verbose_name_plural = verbose_name


class Seal(models.Model):
    STATUS_CHOICES = (
        ('active', '可借用'),
        ('borrowed', '已借出'),
        ('disabled', '已停用'),
    )
    name = models.CharField('印章名称', max_length=200)
    number = models.CharField('印章编号', max_length=50)
    seal_type = models.ForeignKey(SealType, on_delete=models.PROTECT, related_name='seals')
    department = models.ForeignKey(Department, on_delete=models.SET_NULL, null=True, blank=True, related_name='seals')
    keeper = models.OneToOneField(Keeper, on_delete=models.SET_NULL, null=True, blank=True, related_name='seal')
    status = models.CharField('状态', max_length=20, choices=STATUS_CHOICES, default='active')
    approval_template = models.ForeignKey('ApprovalTemplate', on_delete=models.SET_NULL, null=True, blank=True, related_name='seals')
    is_deleted = models.BooleanField('是否删除', default=False)

    class Meta:
        verbose_name = '印章'
        verbose_name_plural = verbose_name

    def __str__(self):
        return f'{self.name} ({self.number})'


class BorrowReason(models.Model):
    name = models.CharField('借用原因', max_length=200)
    is_deleted = models.BooleanField('是否删除', default=False)

    class Meta:
        verbose_name = '借用原因'
        verbose_name_plural = verbose_name

    def __str__(self):
        return self.name


class ApprovalTemplate(models.Model):
    name = models.CharField('模板名称', max_length=200)
    is_deleted = models.BooleanField('是否删除', default=False)

    class Meta:
        verbose_name = '审批模板'
        verbose_name_plural = verbose_name

    def __str__(self):
        return self.name


class ApprovalNode(models.Model):
    APPROVAL_TYPE_CHOICES = (
        ('sequential', '或签'),
        ('countersign', '会签'),
    )
    AUTO_ACTION_CHOICES = (
        ('none', '无操作'),
        ('approve', '自动通过'),
        ('reject', '自动驳回'),
        ('close', '自动关闭'),
    )
    approval_template = models.ForeignKey(ApprovalTemplate, on_delete=models.CASCADE, related_name='nodes')
    name = models.CharField('节点名称', max_length=200)
    order = models.PositiveIntegerField('节点顺序', default=0)
    approval_type = models.CharField('审批类型', max_length=20, choices=APPROVAL_TYPE_CHOICES, default='sequential')
    approvers = models.ManyToManyField(User, blank=True, related_name='approval_nodes')
    departments = models.ManyToManyField(Department, blank=True, related_name='approval_nodes')
    timeout_hours = models.PositiveIntegerField('超时时间(小时)', default=0)
    auto_action_on_timeout = models.CharField('超时自动处理', max_length=20, choices=AUTO_ACTION_CHOICES, default='none')
    is_deleted = models.BooleanField('是否删除', default=False)

    class Meta:
        verbose_name = '审批节点'
        verbose_name_plural = verbose_name
        ordering = ['order']

    def __str__(self):
        return self.name

    def get_all_approvers(self):
        direct_approvers = set(self.approvers.filter(is_deleted=False).values_list('id', flat=True))
        dept_users = set(User.objects.filter(
            department__in=self.departments.filter(is_deleted=False),
            is_deleted=False
        ).values_list('id', flat=True))
        return User.objects.filter(id__in=direct_approvers | dept_users)


class AuditLog:
    @staticmethod
    def log(**kwargs):
        pass


class SealApplication(models.Model):
    STATUS_CHOICES = (
        ('draft', '草稿'),
        ('pending', '待提交'),
        ('approving', '审批中'),
        ('approved', '审批通过'),
        ('rejected', '已驳回'),
        ('returned', '已退回'),
        ('borrowed', '已借出'),
        ('returning', '归还中'),
        ('completed', '已完成'),
        ('cancelled', '已取消'),
        ('closed', '已关闭'),
    )

    applicant = models.ForeignKey(User, on_delete=models.PROTECT, related_name='applications')
    department = models.ForeignKey(Department, on_delete=models.SET_NULL, null=True, blank=True, related_name='applications')
    seal = models.ForeignKey(Seal, on_delete=models.PROTECT, related_name='applications')
    borrow_reason = models.ForeignKey(BorrowReason, on_delete=models.PROTECT, related_name='applications')
    reason_detail = models.TextField('原因详情')
    expected_borrow_date = models.DateField('预计借用日期')
    expected_return_date = models.DateField('预计归还日期')
    actual_borrow_date = models.DateField('实际借用日期', null=True, blank=True)
    actual_return_date = models.DateField('实际归还日期', null=True, blank=True)
    approval_template = models.ForeignKey(ApprovalTemplate, on_delete=models.SET_NULL, null=True, blank=True, related_name='applications')
    current_node = models.ForeignKey(ApprovalNode, on_delete=models.SET_NULL, null=True, blank=True, related_name='current_applications')
    status = models.CharField('状态', max_length=20, choices=STATUS_CHOICES, default='draft')
    is_deleted = models.BooleanField('是否删除', default=False)
    created_at = models.DateTimeField('创建时间', auto_now_add=True)
    updated_at = models.DateTimeField('更新时间', auto_now=True)
    submitted_at = models.DateTimeField('提交时间', null=True, blank=True)

    class Meta:
        verbose_name = '印章借用申请'
        verbose_name_plural = verbose_name
        ordering = ['-created_at']
        app_label = 'tests'

    def __str__(self):
        return f'{self.applicant.username} - {self.seal.name}'

    def delete(self, using=None, keep_parents=False):
        self.is_deleted = True
        self.save()

    def submit(self):
        if self.status != 'draft':
            raise ValueError('只有草稿状态的申请可以提交')
        
        if not self.seal.approval_template:
            raise ValueError('该印章未配置审批模板')
        
        self.approval_template = self.seal.approval_template
        first_node = self.approval_template.nodes.filter(is_deleted=False).order_by('order').first()
        
        if not first_node:
            raise ValueError('审批模板没有配置审批节点')
        
        self.current_node = first_node
        self.status = 'approving'
        self.submitted_at = timezone.now()
        self.save()

        ApprovalRecord.objects.create(
            application=self,
            node=first_node,
            status='pending'
        )

    def return_seal(self):
        if self.status != 'borrowed':
            raise ValueError('只有借出状态的申请可以归还')
        
        self.status = 'returning'
        self.actual_return_date = timezone.now().date()
        self.save()

    def complete_return(self):
        if self.status != 'returning':
            raise ValueError('只有归还中的申请可以完成归还')
        
        self.status = 'completed'
        self.seal.status = 'active'
        self.seal.save()
        self.save()

    def cancel(self):
        if self.status not in ['draft', 'pending', 'approving']:
            raise ValueError('只有草稿、待提交或审批中的申请可以取消')
        
        self.status = 'cancelled'
        self.save()


class ApprovalRecord(models.Model):
    STATUS_CHOICES = (
        ('pending', '待审批'),
        ('approved', '已通过'),
        ('rejected', '已驳回'),
        ('returned', '已退回'),
        ('transferred', '已转交'),
        ('timeout', '超时处理'),
    )

    application = models.ForeignKey(SealApplication, on_delete=models.CASCADE, related_name='approval_records')
    node = models.ForeignKey(ApprovalNode, on_delete=models.PROTECT, related_name='approval_records')
    approver = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='approval_records')
    transfer_to = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='transferred_records')
    status = models.CharField('状态', max_length=20, choices=STATUS_CHOICES, default='pending')
    comment = models.TextField('审批意见', blank=True)
    approvals_count = models.PositiveIntegerField('已审批人数', default=0)
    required_approvals = models.PositiveIntegerField('需要审批人数', default=1)
    approved_at = models.DateTimeField('审批时间', null=True, blank=True)
    created_at = models.DateTimeField('创建时间', auto_now_add=True)
    updated_at = models.DateTimeField('更新时间', auto_now=True)

    class Meta:
        verbose_name = '审批记录'
        verbose_name_plural = verbose_name
        ordering = ['-created_at']
        app_label = 'tests'

    def __str__(self):
        return f'{self.application} - {self.node.name} - {self.get_status_display()}'

    def save(self, *args, **kwargs):
        if self.node.approval_type == 'countersign':
            self.required_approvals = len(self.node.get_all_approvers())
        super().save(*args, **kwargs)

    def check_timeout(self):
        if self.status != 'pending' or self.node.timeout_hours == 0:
            return False
        
        timeout_time = self.created_at + timezone.timedelta(hours=self.node.timeout_hours)
        if timezone.now() >= timeout_time:
            self.status = 'timeout'
            self.comment = f'系统自动超时处理：{self.node.get_auto_action_on_timeout_display()}'
            self.approved_at = timezone.now()
            self.save()
            
            if self.node.auto_action_on_timeout == 'approve':
                self._approve_node()
            elif self.node.auto_action_on_timeout == 'reject':
                self.application.status = 'rejected'
                self.application.save()
            else:
                self.application.status = 'closed'
                self.application.save()
            return True
        return False

    def approve(self, approver, comment=''):
        if self.status != 'pending':
            raise ValueError('该审批节点已处理')
        
        if approver not in self.node.get_all_approvers():
            raise ValueError('您没有权限审批此节点')
        
        if ApprovalAction.objects.filter(record=self, approver=approver, action__in=['approved', 'rejected']).exists():
            raise ValueError('您已经审批过此节点')
        
        ApprovalAction.objects.create(
            record=self,
            approver=approver,
            action='approved',
            comment=comment
        )
        
        self.approvals_count += 1
        self.save()
        
        if self.node.approval_type == 'sequential' or self.approvals_count >= self.required_approvals:
            self.status = 'approved'
            self.approver = approver
            self.comment = comment
            self.approved_at = timezone.now()
            self.save()
            self._approve_node()

    def reject(self, approver, comment=''):
        if self.status != 'pending':
            raise ValueError('该审批节点已处理')
        
        if approver not in self.node.get_all_approvers():
            raise ValueError('您没有权限审批此节点')
        
        ApprovalAction.objects.create(
            record=self,
            approver=approver,
            action='rejected',
            comment=comment
        )
        
        self.status = 'rejected'
        self.approver = approver
        self.comment = comment
        self.approved_at = timezone.now()
        self.save()
        
        self.application.status = 'rejected'
        self.application.save()

    def return_to_applicant(self, approver, comment=''):
        if self.status != 'pending':
            raise ValueError('该审批节点已处理')
        
        if approver not in self.node.get_all_approvers():
            raise ValueError('您没有权限审批此节点')
        
        ApprovalAction.objects.create(
            record=self,
            approver=approver,
            action='returned',
            comment=comment
        )
        
        self.status = 'returned'
        self.approver = approver
        self.comment = comment
        self.approved_at = timezone.now()
        self.save()
        
        self.application.status = 'returned'
        self.application.save()

    def transfer(self, approver, transfer_to, comment=''):
        if self.status != 'pending':
            raise ValueError('该审批节点已处理')
        
        if approver not in self.node.get_all_approvers():
            raise ValueError('您没有权限审批此节点')
        
        ApprovalAction.objects.create(
            record=self,
            approver=approver,
            action='transferred',
            transfer_to=transfer_to,
            comment=comment
        )
        
        self.status = 'transferred'
        self.approver = approver
        self.transfer_to = transfer_to
        self.comment = comment
        self.approved_at = timezone.now()
        self.save()

    def _approve_node(self):
        next_nodes = self.application.approval_template.nodes.filter(
            is_deleted=False,
            order__gt=self.node.order
        ).order_by('order')
        
        if next_nodes.exists():
            next_node = next_nodes.first()
            self.application.current_node = next_node
            self.application.save()
            
            ApprovalRecord.objects.create(
                application=self.application,
                node=next_node,
                status='pending'
            )
        else:
            self.application.status = 'borrowed'
            self.application.seal.status = 'borrowed'
            self.application.seal.save()
            self.application.actual_borrow_date = timezone.now().date()
            self.application.save()


class ApprovalAction(models.Model):
    ACTION_CHOICES = (
        ('approved', '通过'),
        ('rejected', '驳回'),
        ('returned', '退回'),
        ('transferred', '转交'),
    )

    record = models.ForeignKey(ApprovalRecord, on_delete=models.CASCADE, related_name='actions')
    approver = models.ForeignKey(User, on_delete=models.PROTECT, related_name='approval_actions')
    action = models.CharField('操作', max_length=20, choices=ACTION_CHOICES)
    transfer_to = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='transfer_actions')
    comment = models.TextField('审批意见', blank=True)
    created_at = models.DateTimeField('创建时间', auto_now_add=True)

    class Meta:
        verbose_name = '审批操作'
        verbose_name_plural = verbose_name
        ordering = ['-created_at']
        app_label = 'tests'

    def __str__(self):
        return f'{self.approver.username} - {self.get_action_display()}'


class SealRenewal(models.Model):
    STATUS_CHOICES = (
        ('draft', '草稿'),
        ('approving', '审批中'),
        ('approved', '已通过'),
        ('rejected', '已驳回'),
        ('cancelled', '已取消'),
    )

    applicant = models.ForeignKey(User, on_delete=models.PROTECT, related_name='renewals')
    application = models.ForeignKey(SealApplication, on_delete=models.CASCADE, related_name='renewals')
    new_expected_return_date = models.DateField('新预计归还日期')
    renewal_description = models.TextField('续借说明')
    original_expected_return_date = models.DateField('原预计归还日期')
    approval_template = models.ForeignKey(ApprovalTemplate, on_delete=models.SET_NULL, null=True, blank=True, related_name='renewals')
    current_node = models.ForeignKey(ApprovalNode, on_delete=models.SET_NULL, null=True, blank=True, related_name='current_renewals')
    status = models.CharField('状态', max_length=20, choices=STATUS_CHOICES, default='draft')
    is_deleted = models.BooleanField('是否删除', default=False)
    created_at = models.DateTimeField('创建时间', auto_now_add=True)
    updated_at = models.DateTimeField('更新时间', auto_now=True)
    submitted_at = models.DateTimeField('提交时间', null=True, blank=True)
    approved_at = models.DateTimeField('审批通过时间', null=True, blank=True)

    class Meta:
        verbose_name = '印章续借申请'
        verbose_name_plural = verbose_name
        ordering = ['-created_at']
        app_label = 'tests'


class RenewalApprovalRecord(models.Model):
    STATUS_CHOICES = (
        ('pending', '待审批'),
        ('approved', '已通过'),
        ('rejected', '已驳回'),
        ('returned', '已退回'),
        ('transferred', '已转交'),
        ('timeout', '超时处理'),
    )

    renewal = models.ForeignKey(SealRenewal, on_delete=models.CASCADE, related_name='approval_records')
    node = models.ForeignKey(ApprovalNode, on_delete=models.PROTECT, related_name='renewal_approval_records')
    approver = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='renewal_approval_records')
    transfer_to = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='renewal_transferred_records')
    status = models.CharField('状态', max_length=20, choices=STATUS_CHOICES, default='pending')
    comment = models.TextField('审批意见', blank=True)
    approvals_count = models.PositiveIntegerField('已审批人数', default=0)
    required_approvals = models.PositiveIntegerField('需要审批人数', default=1)
    approved_at = models.DateTimeField('审批时间', null=True, blank=True)
    created_at = models.DateTimeField('创建时间', auto_now_add=True)
    updated_at = models.DateTimeField('更新时间', auto_now=True)

    class Meta:
        verbose_name = '续借审批记录'
        verbose_name_plural = verbose_name
        ordering = ['-created_at']
        app_label = 'tests'


class RenewalApprovalAction(models.Model):
    ACTION_CHOICES = (
        ('approved', '通过'),
        ('rejected', '驳回'),
        ('returned', '退回'),
        ('transferred', '转交'),
    )

    record = models.ForeignKey(RenewalApprovalRecord, on_delete=models.CASCADE, related_name='actions')
    approver = models.ForeignKey(User, on_delete=models.PROTECT, related_name='renewal_approval_actions')
    action = models.CharField('操作', max_length=20, choices=ACTION_CHOICES)
    transfer_to = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='renewal_transfer_actions')
    comment = models.TextField('审批意见', blank=True)
    created_at = models.DateTimeField('创建时间', auto_now_add=True)

    class Meta:
        verbose_name = '续借审批操作'
        verbose_name_plural = verbose_name
        ordering = ['-created_at']
        app_label = 'tests'


class InventoryTask(models.Model):
    SCOPE_TYPE_CHOICES = (
        ('all', '全部印章'),
        ('department', '按部门'),
        ('seal_type', '按印章类型'),
        ('specific', '指定印章'),
    )
    STATUS_CHOICES = (
        ('draft', '草稿'),
        ('pending', '待开始'),
        ('in_progress', '进行中'),
        ('completed', '已完成'),
        ('cancelled', '已取消'),
    )

    name = models.CharField('盘点名称', max_length=200)
    scope_type = models.CharField('盘点范围类型', max_length=20, choices=SCOPE_TYPE_CHOICES, default='all')
    departments = models.ManyToManyField(Department, blank=True, related_name='inventory_tasks')
    seal_types = models.ManyToManyField(SealType, blank=True, related_name='inventory_tasks')
    specific_seals = models.ManyToManyField(Seal, blank=True, related_name='specific_inventory_tasks')
    creator = models.ForeignKey(User, on_delete=models.PROTECT, related_name='created_inventory_tasks')
    responsible_person = models.ForeignKey(User, on_delete=models.PROTECT, related_name='responsible_inventory_tasks')
    start_time = models.DateTimeField('开始时间')
    end_time = models.DateTimeField('截止时间')
    remark = models.TextField('备注', blank=True)
    status = models.CharField('状态', max_length=20, choices=STATUS_CHOICES, default='draft')
    is_deleted = models.BooleanField('是否删除', default=False)
    created_at = models.DateTimeField('创建时间', auto_now_add=True)
    updated_at = models.DateTimeField('更新时间', auto_now=True)
    started_at = models.DateTimeField('实际开始时间', null=True, blank=True)
    completed_at = models.DateTimeField('实际完成时间', null=True, blank=True)

    class Meta:
        verbose_name = '盘点任务'
        verbose_name_plural = verbose_name
        ordering = ['-created_at']
        app_label = 'tests'


class InventoryItem(models.Model):
    STATUS_CHOICES = (
        ('pending', '待盘点'),
        ('normal', '正常'),
        ('missing', '缺失'),
        ('damaged', '损坏'),
        ('info_mismatch', '信息不符'),
        ('location_abnormal', '位置异常'),
    )

    task = models.ForeignKey(InventoryTask, on_delete=models.CASCADE, related_name='items')
    seal = models.ForeignKey(Seal, on_delete=models.PROTECT, related_name='inventory_items')
    original_department = models.ForeignKey(Department, on_delete=models.SET_NULL, null=True, blank=True, related_name='inventory_items_dept')
    original_keeper = models.ForeignKey(Keeper, on_delete=models.SET_NULL, null=True, blank=True, related_name='inventory_items_keeper')
    original_status = models.CharField('原状态', max_length=20, blank=True)
    status = models.CharField('盘点状态', max_length=20, choices=STATUS_CHOICES, default='pending')
    description = models.TextField('盘点说明', blank=True)
    checked_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='checked_inventory_items')
    checked_at = models.DateTimeField('盘点时间', null=True, blank=True)
    is_abnormal = models.BooleanField('是否异常', default=False)
    abnormal_confirmed = models.BooleanField('异常已确认', default=False)
    confirmed_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='confirmed_inventory_items')
    confirmed_at = models.DateTimeField('异常确认时间', null=True, blank=True)
    confirm_remark = models.TextField('异常确认备注', blank=True)
    created_at = models.DateTimeField('创建时间', auto_now_add=True)
    updated_at = models.DateTimeField('更新时间', auto_now=True)

    class Meta:
        verbose_name = '盘点明细'
        verbose_name_plural = verbose_name
        ordering = ['task', 'id']
        unique_together = [('task', 'seal')]
        app_label = 'tests'
