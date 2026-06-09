from rest_framework import serializers
from .models import (
    SealApplication, ApprovalRecord, ApprovalAction,
    SealRenewal, RenewalApprovalRecord, RenewalApprovalAction,
    InventoryTask, InventoryItem
)


class ApprovalActionSerializer(serializers.ModelSerializer):
    approver_name = serializers.CharField(source='approver.username', read_only=True)
    transfer_to_name = serializers.CharField(source='transfer_to.username', read_only=True)
    action_display = serializers.CharField(source='get_action_display', read_only=True)

    class Meta:
        model = ApprovalAction
        fields = ['id', 'approver', 'approver_name', 'action', 'action_display',
                  'transfer_to', 'transfer_to_name', 'comment', 'created_at']
        read_only_fields = ['created_at']


class ApprovalRecordSerializer(serializers.ModelSerializer):
    node_name = serializers.CharField(source='node.name', read_only=True)
    approver_name = serializers.CharField(source='approver.username', read_only=True)
    transfer_to_name = serializers.CharField(source='transfer_to.username', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    actions = ApprovalActionSerializer(many=True, read_only=True)

    class Meta:
        model = ApprovalRecord
        fields = ['id', 'node', 'node_name', 'approver', 'approver_name', 'transfer_to',
                  'transfer_to_name', 'status', 'status_display', 'comment', 'approvals_count',
                  'required_approvals', 'approved_at', 'actions', 'created_at', 'updated_at']
        read_only_fields = ['created_at', 'updated_at']


class SealApplicationSerializer(serializers.ModelSerializer):
    applicant_name = serializers.CharField(source='applicant.username', read_only=True)
    department_name = serializers.CharField(source='department.name', read_only=True)
    seal_name = serializers.CharField(source='seal.name', read_only=True)
    seal_number = serializers.CharField(source='seal.number', read_only=True)
    borrow_reason_name = serializers.CharField(source='borrow_reason.name', read_only=True)
    approval_template_name = serializers.CharField(source='approval_template.name', read_only=True)
    current_node_name = serializers.CharField(source='current_node.name', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)

    class Meta:
        model = SealApplication
        fields = ['id', 'applicant', 'applicant_name', 'department', 'department_name',
                  'seal', 'seal_name', 'seal_number', 'borrow_reason', 'borrow_reason_name',
                  'reason_detail', 'expected_borrow_date', 'expected_return_date',
                  'actual_borrow_date', 'actual_return_date', 'approval_template',
                  'approval_template_name', 'current_node', 'current_node_name',
                  'status', 'status_display', 'submitted_at', 'created_at', 'updated_at']
        read_only_fields = ['created_at', 'updated_at', 'submitted_at']


class SealApplicationDetailSerializer(SealApplicationSerializer):
    approval_records = ApprovalRecordSerializer(many=True, read_only=True)

    class Meta(SealApplicationSerializer.Meta):
        fields = SealApplicationSerializer.Meta.fields + ['approval_records']


class SealApplicationCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = SealApplication
        fields = ['seal', 'borrow_reason', 'reason_detail', 'expected_borrow_date', 'expected_return_date']


class ApprovalActionCreateSerializer(serializers.Serializer):
    action = serializers.ChoiceField(choices=['approve', 'reject', 'return', 'transfer'])
    comment = serializers.CharField(required=False, allow_blank=True)
    transfer_to = serializers.IntegerField(required=False)


class RenewalApprovalActionSerializer(serializers.ModelSerializer):
    approver_name = serializers.CharField(source='approver.username', read_only=True)
    transfer_to_name = serializers.CharField(source='transfer_to.username', read_only=True)
    action_display = serializers.CharField(source='get_action_display', read_only=True)

    class Meta:
        model = RenewalApprovalAction
        fields = ['id', 'approver', 'approver_name', 'action', 'action_display',
                  'transfer_to', 'transfer_to_name', 'comment', 'created_at']
        read_only_fields = ['created_at']


class RenewalApprovalRecordSerializer(serializers.ModelSerializer):
    node_name = serializers.CharField(source='node.name', read_only=True)
    approver_name = serializers.CharField(source='approver.username', read_only=True)
    transfer_to_name = serializers.CharField(source='transfer_to.username', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    actions = RenewalApprovalActionSerializer(many=True, read_only=True)

    class Meta:
        model = RenewalApprovalRecord
        fields = ['id', 'renewal', 'node', 'node_name', 'approver', 'approver_name', 
                  'transfer_to', 'transfer_to_name', 'status', 'status_display', 
                  'comment', 'approvals_count', 'required_approvals', 'approved_at', 
                  'actions', 'created_at', 'updated_at']
        read_only_fields = ['created_at', 'updated_at']


class SealRenewalSerializer(serializers.ModelSerializer):
    applicant_name = serializers.CharField(source='applicant.username', read_only=True)
    application_seal_name = serializers.CharField(source='application.seal.name', read_only=True)
    application_seal_number = serializers.CharField(source='application.seal.number', read_only=True)
    approval_template_name = serializers.CharField(source='approval_template.name', read_only=True)
    current_node_name = serializers.CharField(source='current_node.name', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)

    class Meta:
        model = SealRenewal
        fields = ['id', 'application', 'application_seal_name', 'application_seal_number',
                  'applicant', 'applicant_name', 'new_expected_return_date', 
                  'renewal_description', 'original_expected_return_date', 
                  'approval_template', 'approval_template_name', 'current_node', 
                  'current_node_name', 'status', 'status_display', 
                  'submitted_at', 'approved_at', 'created_at', 'updated_at']
        read_only_fields = ['created_at', 'updated_at', 'submitted_at', 'approved_at', 
                            'original_expected_return_date', 'applicant']


class SealRenewalDetailSerializer(SealRenewalSerializer):
    approval_records = RenewalApprovalRecordSerializer(many=True, read_only=True)

    class Meta(SealRenewalSerializer.Meta):
        fields = SealRenewalSerializer.Meta.fields + ['approval_records']


class SealRenewalCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = SealRenewal
        fields = ['application', 'new_expected_return_date', 'renewal_description']


class InventoryItemSerializer(serializers.ModelSerializer):
    seal_name = serializers.CharField(source='seal.name', read_only=True)
    seal_number = serializers.CharField(source='seal.number', read_only=True)
    seal_type_name = serializers.CharField(source='seal.seal_type.name', read_only=True)
    department_name = serializers.CharField(source='seal.department.name', read_only=True)
    keeper_name = serializers.SerializerMethodField()
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    checked_by_name = serializers.CharField(source='checked_by.username', read_only=True)
    confirmed_by_name = serializers.CharField(source='confirmed_by.username', read_only=True)

    class Meta:
        model = InventoryItem
        fields = ['id', 'task', 'seal', 'seal_name', 'seal_number', 'seal_type_name',
                  'department_name', 'keeper_name', 'original_status', 'status',
                  'status_display', 'description', 'checked_by', 'checked_by_name',
                  'checked_at', 'is_abnormal', 'abnormal_confirmed', 'confirmed_by',
                  'confirmed_by_name', 'confirmed_at', 'confirm_remark',
                  'created_at', 'updated_at']
        read_only_fields = ['created_at', 'updated_at', 'is_abnormal', 'abnormal_confirmed']

    def get_keeper_name(self, obj):
        return obj.seal.keeper.user.username if obj.seal.keeper and obj.seal.keeper.user else None


class InventoryItemCheckSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=['normal', 'missing', 'damaged', 'info_mismatch', 'location_abnormal'])
    description = serializers.CharField(required=False, allow_blank=True)


class InventoryItemConfirmSerializer(serializers.Serializer):
    confirm_remark = serializers.CharField(required=False, allow_blank=True)


class InventoryTaskSerializer(serializers.ModelSerializer):
    creator_name = serializers.CharField(source='creator.username', read_only=True)
    responsible_person_name = serializers.CharField(source='responsible_person.username', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    scope_type_display = serializers.CharField(source='get_scope_type_display', read_only=True)
    department_names = serializers.SerializerMethodField()
    seal_type_names = serializers.SerializerMethodField()
    total_count = serializers.IntegerField(read_only=True)
    completed_count = serializers.IntegerField(read_only=True)
    progress_percentage = serializers.IntegerField(read_only=True)
    abnormal_count = serializers.IntegerField(read_only=True)
    confirmed_abnormal_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = InventoryTask
        fields = ['id', 'name', 'scope_type', 'scope_type_display', 'departments',
                  'department_names', 'seal_types', 'seal_type_names', 'specific_seals',
                  'creator', 'creator_name', 'responsible_person', 'responsible_person_name',
                  'start_time', 'end_time', 'remark', 'status', 'status_display',
                  'total_count', 'completed_count', 'progress_percentage',
                  'abnormal_count', 'confirmed_abnormal_count',
                  'created_at', 'updated_at', 'started_at', 'completed_at']
        read_only_fields = ['created_at', 'updated_at', 'started_at', 'completed_at', 'creator']

    def validate(self, data):
        start_time = data.get('start_time', self.instance.start_time if self.instance else None)
        end_time = data.get('end_time', self.instance.end_time if self.instance else None)
        
        if start_time and end_time and start_time >= end_time:
            raise serializers.ValidationError('开始时间必须早于结束时间')
        
        scope_type = data.get('scope_type', self.instance.scope_type if self.instance else None)
        if scope_type == 'department':
            departments = data.get('departments', [])
            if not departments and self.instance:
                departments = self.instance.departments.all()
            if not departments:
                raise serializers.ValidationError('按部门盘点时，必须选择至少一个部门')
        
        if scope_type == 'seal_type':
            seal_types = data.get('seal_types', [])
            if not seal_types and self.instance:
                seal_types = self.instance.seal_types.all()
            if not seal_types:
                raise serializers.ValidationError('按印章类型盘点时，必须选择至少一个印章类型')
        
        if scope_type == 'specific':
            specific_seals = data.get('specific_seals', [])
            if not specific_seals and self.instance:
                specific_seals = self.instance.specific_seals.all()
            if not specific_seals:
                raise serializers.ValidationError('指定印章盘点时，必须选择至少一枚印章')
        
        return data

    def get_department_names(self, obj):
        return list(obj.departments.filter(is_deleted=False).values_list('name', flat=True))

    def get_seal_type_names(self, obj):
        return list(obj.seal_types.filter(is_deleted=False).values_list('name', flat=True))


class InventoryTaskDetailSerializer(InventoryTaskSerializer):
    items = InventoryItemSerializer(many=True, read_only=True)
    abnormal_items = serializers.SerializerMethodField()

    class Meta(InventoryTaskSerializer.Meta):
        fields = InventoryTaskSerializer.Meta.fields + ['items', 'abnormal_items']

    def get_abnormal_items(self, obj):
        abnormal_items = obj.items.filter(is_abnormal=True)
        return InventoryItemSerializer(abnormal_items, many=True).data


class InventoryTaskCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = InventoryTask
        fields = ['id', 'name', 'scope_type', 'departments', 'seal_types', 'specific_seals',
                  'responsible_person', 'start_time', 'end_time', 'remark']
        read_only_fields = ['id']

    def validate(self, data):
        if data['start_time'] >= data['end_time']:
            raise serializers.ValidationError('开始时间必须早于结束时间')
        
        scope_type = data['scope_type']
        if scope_type == 'department' and not data.get('departments'):
            raise serializers.ValidationError('按部门盘点时，必须选择至少一个部门')
        
        if scope_type == 'seal_type' and not data.get('seal_types'):
            raise serializers.ValidationError('按印章类型盘点时，必须选择至少一个印章类型')
        
        if scope_type == 'specific' and not data.get('specific_seals'):
            raise serializers.ValidationError('指定印章盘点时，必须选择至少一枚印章')
        
        return data
