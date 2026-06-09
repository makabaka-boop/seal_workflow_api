import pytest
from datetime import datetime, timedelta
from django.utils import timezone
from rest_framework import serializers
from tests.models import (
    SealApplication, ApprovalRecord, ApprovalAction,
    SealRenewal, RenewalApprovalRecord, RenewalApprovalAction,
    InventoryTask, InventoryItem, User, Department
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


class InventoryTaskSerializer(serializers.ModelSerializer):
    creator_name = serializers.CharField(source='creator.username', read_only=True)
    responsible_person_name = serializers.CharField(source='responsible_person.username', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    scope_type_display = serializers.CharField(source='get_scope_type_display', read_only=True)
    department_names = serializers.SerializerMethodField()
    seal_type_names = serializers.SerializerMethodField()

    class Meta:
        model = InventoryTask
        fields = ['id', 'name', 'scope_type', 'scope_type_display', 'departments',
                  'department_names', 'seal_types', 'seal_type_names', 'specific_seals',
                  'creator', 'creator_name', 'responsible_person', 'responsible_person_name',
                  'start_time', 'end_time', 'remark', 'status', 'status_display',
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


@pytest.mark.django_db
class TestSealApplicationSerializer:

    def test_seal_application_serializer_output(self, draft_application):
        serializer = SealApplicationSerializer(draft_application)
        data = serializer.data
        assert data['applicant_name'] == draft_application.applicant.username
        assert data['seal_name'] == draft_application.seal.name
        assert data['seal_number'] == draft_application.seal.number
        assert data['department_name'] == draft_application.department.name
        assert data['borrow_reason_name'] == draft_application.borrow_reason.name
        assert data['status_display'] == '草稿'
        assert 'status' in data
        assert 'reason_detail' in data

    def test_seal_application_detail_serializer(self, approving_application, pending_record):
        serializer = SealApplicationDetailSerializer(approving_application)
        data = serializer.data
        assert 'approval_records' in data
        assert len(data['approval_records']) >= 1

    def test_seal_application_create_serializer_valid(self, seal, borrow_reason):
        data = {
            'seal': seal.id,
            'borrow_reason': borrow_reason.id,
            'reason_detail': '测试申请',
            'expected_borrow_date': '2024-01-01',
            'expected_return_date': '2024-01-05'
        }
        serializer = SealApplicationCreateSerializer(data=data)
        assert serializer.is_valid(), serializer.errors

    def test_seal_application_create_serializer_missing_fields(self):
        data = {
            'reason_detail': '测试申请',
        }
        serializer = SealApplicationCreateSerializer(data=data)
        assert not serializer.is_valid()
        assert 'seal' in serializer.errors
        assert 'borrow_reason' in serializer.errors
        assert 'expected_borrow_date' in serializer.errors
        assert 'expected_return_date' in serializer.errors


@pytest.mark.django_db
class TestApprovalRecordSerializer:

    def test_approval_record_serializer_output(self, pending_record, approver_user):
        serializer = ApprovalRecordSerializer(pending_record)
        data = serializer.data
        assert data['node_name'] == pending_record.node.name
        assert data['status_display'] == '待审批'
        assert 'actions' in data
        assert isinstance(data['actions'], list)


@pytest.mark.django_db
class TestInventoryTaskSerializer:

    def _create_task_data(self, creator, responsible_person, scope_type='all'):
        now = timezone.now()
        return {
            'name': '测试盘点任务',
            'scope_type': scope_type,
            'responsible_person': responsible_person.id,
            'start_time': now,
            'end_time': now + timedelta(hours=2),
            'remark': '测试备注'
        }

    def test_validate_start_time_after_end_time(self, admin_user, approver_user):
        now = timezone.now()
        data = self._create_task_data(admin_user, approver_user)
        data['start_time'] = now + timedelta(hours=5)
        data['end_time'] = now
        serializer = InventoryTaskCreateSerializer(data=data)
        assert not serializer.is_valid()
        assert '开始时间必须早于结束时间' in str(serializer.errors)

    def test_validate_department_scope_requires_departments(self, admin_user, approver_user):
        data = self._create_task_data(admin_user, approver_user, scope_type='department')
        serializer = InventoryTaskCreateSerializer(data=data)
        assert not serializer.is_valid()
        assert '按部门盘点时，必须选择至少一个部门' in str(serializer.errors)

    def test_validate_seal_type_scope_requires_types(self, admin_user, approver_user):
        data = self._create_task_data(admin_user, approver_user, scope_type='seal_type')
        serializer = InventoryTaskCreateSerializer(data=data)
        assert not serializer.is_valid()
        assert '按印章类型盘点时，必须选择至少一个印章类型' in str(serializer.errors)

    def test_validate_specific_scope_requires_seals(self, admin_user, approver_user):
        data = self._create_task_data(admin_user, approver_user, scope_type='specific')
        serializer = InventoryTaskCreateSerializer(data=data)
        assert not serializer.is_valid()
        assert '指定印章盘点时，必须选择至少一枚印章' in str(serializer.errors)

    def test_validate_all_scope_no_restrictions(self, admin_user, approver_user):
        data = self._create_task_data(admin_user, approver_user, scope_type='all')
        serializer = InventoryTaskCreateSerializer(data=data)
        assert serializer.is_valid(), serializer.errors

    def test_validate_update_with_existing_departments(self, admin_user, approver_user, department):
        from tests.models import InventoryTask
        now = timezone.now()
        task = InventoryTask.objects.create(
            name='现有任务',
            scope_type='department',
            creator=admin_user,
            responsible_person=approver_user,
            start_time=now,
            end_time=now + timedelta(hours=2)
        )
        task.departments.add(department)
        serializer = InventoryTaskSerializer(
            instance=task,
            data={'name': '更新名称'},
            partial=True
        )
        assert serializer.is_valid(), serializer.errors

    def test_department_names_method(self, admin_user, approver_user, department):
        from tests.models import InventoryTask
        now = timezone.now()
        task = InventoryTask.objects.create(
            name='测试任务',
            scope_type='department',
            creator=admin_user,
            responsible_person=approver_user,
            start_time=now,
            end_time=now + timedelta(hours=2)
        )
        task.departments.add(department)
        serializer = InventoryTaskSerializer(task)
        assert department.name in serializer.data['department_names']
