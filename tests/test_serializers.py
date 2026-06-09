import pytest
from datetime import timedelta
from django.utils import timezone
from rest_framework import serializers as drf_serializers

from applications.serializers import (
    InventoryTaskCreateSerializer,
    InventoryTaskSerializer,
    ApprovalActionCreateSerializer,
    SealApplicationCreateSerializer,
    SealApplicationSerializer,
)
from applications.models import InventoryTask, SealApplication
from users.models import Department
from seals.models import Seal, SealType
from workflow.models import ApprovalTemplate, ApprovalNode


@pytest.mark.django_db
class TestInventoryTaskCreateSerializer:

    def _build_valid_data(self, department, seal_type, seal, user, scope_type='all'):
        now = timezone.now()
        data = {
            'name': '测试盘点任务',
            'scope_type': scope_type,
            'responsible_person': user.pk,
            'start_time': now,
            'end_time': now + timedelta(days=7),
            'remark': '测试备注',
        }
        if scope_type == 'department':
            data['departments'] = [department.pk]
        elif scope_type == 'seal_type':
            data['seal_types'] = [seal_type.pk]
        elif scope_type == 'specific':
            data['specific_seals'] = [seal.pk]
        return data

    def test_valid_data_scope_all(self, user, department, seal_type, seal):
        data = self._build_valid_data(department, seal_type, seal, user, scope_type='all')
        serializer = InventoryTaskCreateSerializer(data=data)
        assert serializer.is_valid(), serializer.errors

    def test_valid_data_scope_department(self, user, department, seal_type, seal):
        data = self._build_valid_data(department, seal_type, seal, user, scope_type='department')
        serializer = InventoryTaskCreateSerializer(data=data)
        assert serializer.is_valid(), serializer.errors

    def test_valid_data_scope_seal_type(self, user, department, seal_type, seal):
        data = self._build_valid_data(department, seal_type, seal, user, scope_type='seal_type')
        serializer = InventoryTaskCreateSerializer(data=data)
        assert serializer.is_valid(), serializer.errors

    def test_valid_data_scope_specific(self, user, department, seal_type, seal):
        data = self._build_valid_data(department, seal_type, seal, user, scope_type='specific')
        serializer = InventoryTaskCreateSerializer(data=data)
        assert serializer.is_valid(), serializer.errors

    def test_start_time_equal_end_time_raises_error(self, user, department, seal_type, seal):
        now = timezone.now()
        data = self._build_valid_data(department, seal_type, seal, user)
        data['start_time'] = now
        data['end_time'] = now
        serializer = InventoryTaskCreateSerializer(data=data)
        assert not serializer.is_valid()
        assert '开始时间必须早于结束时间' in str(serializer.errors)

    def test_start_time_after_end_time_raises_error(self, user, department, seal_type, seal):
        now = timezone.now()
        data = self._build_valid_data(department, seal_type, seal, user)
        data['start_time'] = now + timedelta(days=10)
        data['end_time'] = now
        serializer = InventoryTaskCreateSerializer(data=data)
        assert not serializer.is_valid()
        assert '开始时间必须早于结束时间' in str(serializer.errors)

    def test_scope_department_without_departments_raises_error(self, user, department, seal_type, seal):
        data = self._build_valid_data(department, seal_type, seal, user, scope_type='department')
        data['departments'] = []
        serializer = InventoryTaskCreateSerializer(data=data)
        assert not serializer.is_valid()
        assert '按部门盘点时，必须选择至少一个部门' in str(serializer.errors)

    def test_scope_department_missing_departments_key_raises_error(self, user, department, seal_type, seal):
        data = self._build_valid_data(department, seal_type, seal, user, scope_type='department')
        del data['departments']
        serializer = InventoryTaskCreateSerializer(data=data)
        assert not serializer.is_valid()
        assert '按部门盘点时，必须选择至少一个部门' in str(serializer.errors)

    def test_scope_seal_type_without_seal_types_raises_error(self, user, department, seal_type, seal):
        data = self._build_valid_data(department, seal_type, seal, user, scope_type='seal_type')
        data['seal_types'] = []
        serializer = InventoryTaskCreateSerializer(data=data)
        assert not serializer.is_valid()
        assert '按印章类型盘点时，必须选择至少一个印章类型' in str(serializer.errors)

    def test_scope_seal_type_missing_seal_types_key_raises_error(self, user, department, seal_type, seal):
        data = self._build_valid_data(department, seal_type, seal, user, scope_type='seal_type')
        del data['seal_types']
        serializer = InventoryTaskCreateSerializer(data=data)
        assert not serializer.is_valid()
        assert '按印章类型盘点时，必须选择至少一个印章类型' in str(serializer.errors)

    def test_scope_specific_without_specific_seals_raises_error(self, user, department, seal_type, seal):
        data = self._build_valid_data(department, seal_type, seal, user, scope_type='specific')
        data['specific_seals'] = []
        serializer = InventoryTaskCreateSerializer(data=data)
        assert not serializer.is_valid()
        assert '指定印章盘点时，必须选择至少一枚印章' in str(serializer.errors)

    def test_scope_specific_missing_specific_seals_key_raises_error(self, user, department, seal_type, seal):
        data = self._build_valid_data(department, seal_type, seal, user, scope_type='specific')
        del data['specific_seals']
        serializer = InventoryTaskCreateSerializer(data=data)
        assert not serializer.is_valid()
        assert '指定印章盘点时，必须选择至少一枚印章' in str(serializer.errors)

    def test_scope_all_with_no_extra_fields_is_valid(self, user, department, seal_type, seal):
        data = self._build_valid_data(department, seal_type, seal, user, scope_type='all')
        assert 'departments' not in data
        assert 'seal_types' not in data
        assert 'specific_seals' not in data
        serializer = InventoryTaskCreateSerializer(data=data)
        assert serializer.is_valid(), serializer.errors

    def test_scope_department_with_multiple_departments(self, user, department, seal_type, seal):
        dept2 = Department.objects.create(name='测试部门2')
        data = self._build_valid_data(department, seal_type, seal, user, scope_type='department')
        data['departments'] = [department.pk, dept2.pk]
        serializer = InventoryTaskCreateSerializer(data=data)
        assert serializer.is_valid(), serializer.errors

    def test_scope_seal_type_with_multiple_seal_types(self, user, department, seal_type, seal):
        st2 = SealType.objects.create(name='合同章')
        data = self._build_valid_data(department, seal_type, seal, user, scope_type='seal_type')
        data['seal_types'] = [seal_type.pk, st2.pk]
        serializer = InventoryTaskCreateSerializer(data=data)
        assert serializer.is_valid(), serializer.errors

    def test_scope_specific_with_multiple_seals(self, user, department, seal_type, seal, approval_template):
        seal2 = Seal.objects.create(
            name='测试印章2',
            number='SEAL-099',
            status='active',
            approval_template=approval_template,
            department=department,
            seal_type=seal_type,
        )
        data = self._build_valid_data(department, seal_type, seal, user, scope_type='specific')
        data['specific_seals'] = [seal.pk, seal2.pk]
        serializer = InventoryTaskCreateSerializer(data=data)
        assert serializer.is_valid(), serializer.errors

    def test_validated_data_contains_all_fields(self, user, department, seal_type, seal):
        data = self._build_valid_data(department, seal_type, seal, user, scope_type='all')
        serializer = InventoryTaskCreateSerializer(data=data)
        assert serializer.is_valid()
        validated = serializer.validated_data
        assert validated['name'] == '测试盘点任务'
        assert validated['scope_type'] == 'all'
        assert validated['responsible_person'] == user
        assert validated['start_time'] == data['start_time']
        assert validated['end_time'] == data['end_time']
        assert validated['remark'] == '测试备注'


@pytest.mark.django_db
class TestInventoryTaskSerializer:

    def _create_task(self, user, department, seal_type, seal, scope_type='all'):
        now = timezone.now()
        task = InventoryTask.objects.create(
            name='测试盘点任务',
            scope_type=scope_type,
            creator=user,
            responsible_person=user,
            start_time=now,
            end_time=now + timedelta(days=7),
            remark='测试备注',
        )
        if scope_type == 'department':
            task.departments.add(department)
        elif scope_type == 'seal_type':
            task.seal_types.add(seal_type)
        elif scope_type == 'specific':
            task.specific_seals.add(seal)
        return task

    def test_valid_update_with_same_scope_type(self, user, department, seal_type, seal):
        task = self._create_task(user, department, seal_type, seal, scope_type='department')
        data = {'name': '更新后的名称'}
        serializer = InventoryTaskSerializer(task, data=data, partial=True)
        assert serializer.is_valid(), serializer.errors

    def test_valid_full_update(self, user, department, seal_type, seal):
        task = self._create_task(user, department, seal_type, seal, scope_type='all')
        now = timezone.now()
        data = {
            'name': '更新名称',
            'scope_type': 'all',
            'start_time': now,
            'end_time': now + timedelta(days=3),
        }
        serializer = InventoryTaskSerializer(task, data=data, partial=True)
        assert serializer.is_valid(), serializer.errors

    def test_update_start_time_after_end_time_raises_error(self, user, department, seal_type, seal):
        task = self._create_task(user, department, seal_type, seal)
        now = timezone.now()
        data = {
            'start_time': now + timedelta(days=10),
            'end_time': now,
        }
        serializer = InventoryTaskSerializer(task, data=data, partial=True)
        assert not serializer.is_valid()
        assert '开始时间必须早于结束时间' in str(serializer.errors)

    def test_update_start_time_uses_instance_end_time(self, user, department, seal_type, seal):
        task = self._create_task(user, department, seal_type, seal)
        data = {
            'start_time': task.end_time + timedelta(days=1),
        }
        serializer = InventoryTaskSerializer(task, data=data, partial=True)
        assert not serializer.is_valid()
        assert '开始时间必须早于结束时间' in str(serializer.errors)

    def test_update_end_time_uses_instance_start_time(self, user, department, seal_type, seal):
        task = self._create_task(user, department, seal_type, seal)
        data = {
            'end_time': task.start_time - timedelta(days=1),
        }
        serializer = InventoryTaskSerializer(task, data=data, partial=True)
        assert not serializer.is_valid()
        assert '开始时间必须早于结束时间' in str(serializer.errors)

    def test_update_start_time_equal_end_time_raises_error(self, user, department, seal_type, seal):
        task = self._create_task(user, department, seal_type, seal)
        data = {
            'start_time': task.end_time,
        }
        serializer = InventoryTaskSerializer(task, data=data, partial=True)
        assert not serializer.is_valid()
        assert '开始时间必须早于结束时间' in str(serializer.errors)

    def test_update_valid_start_time_with_instance_end_time(self, user, department, seal_type, seal):
        task = self._create_task(user, department, seal_type, seal)
        data = {
            'start_time': task.start_time - timedelta(days=1),
        }
        serializer = InventoryTaskSerializer(task, data=data, partial=True)
        assert serializer.is_valid(), serializer.errors

    def test_update_valid_end_time_with_instance_start_time(self, user, department, seal_type, seal):
        task = self._create_task(user, department, seal_type, seal)
        data = {
            'end_time': task.end_time + timedelta(days=1),
        }
        serializer = InventoryTaskSerializer(task, data=data, partial=True)
        assert serializer.is_valid(), serializer.errors

    def test_update_scope_department_without_departments_in_data_uses_instance(self, user, department, seal_type, seal):
        task = self._create_task(user, department, seal_type, seal, scope_type='department')
        data = {'name': '更新名称'}
        serializer = InventoryTaskSerializer(task, data=data, partial=True)
        assert serializer.is_valid(), serializer.errors

    def test_update_scope_department_with_empty_departments_and_no_instance_departments(self, user, department, seal_type, seal):
        task = self._create_task(user, department, seal_type, seal, scope_type='department')
        task.departments.clear()
        data = {'scope_type': 'department', 'departments': []}
        serializer = InventoryTaskSerializer(task, data=data, partial=True)
        assert not serializer.is_valid()
        assert '按部门盘点时，必须选择至少一个部门' in str(serializer.errors)

    def test_update_scope_department_with_departments_in_data(self, user, department, seal_type, seal):
        task = self._create_task(user, department, seal_type, seal, scope_type='all')
        data = {'scope_type': 'department', 'departments': [department.pk]}
        serializer = InventoryTaskSerializer(task, data=data, partial=True)
        assert serializer.is_valid(), serializer.errors

    def test_update_scope_seal_type_without_seal_types_in_data_uses_instance(self, user, department, seal_type, seal):
        task = self._create_task(user, department, seal_type, seal, scope_type='seal_type')
        data = {'name': '更新名称'}
        serializer = InventoryTaskSerializer(task, data=data, partial=True)
        assert serializer.is_valid(), serializer.errors

    def test_update_scope_seal_type_with_empty_seal_types_and_no_instance(self, user, department, seal_type, seal):
        task = self._create_task(user, department, seal_type, seal, scope_type='seal_type')
        task.seal_types.clear()
        data = {'scope_type': 'seal_type', 'seal_types': []}
        serializer = InventoryTaskSerializer(task, data=data, partial=True)
        assert not serializer.is_valid()
        assert '按印章类型盘点时，必须选择至少一个印章类型' in str(serializer.errors)

    def test_update_scope_seal_type_with_seal_types_in_data(self, user, department, seal_type, seal):
        task = self._create_task(user, department, seal_type, seal, scope_type='all')
        data = {'scope_type': 'seal_type', 'seal_types': [seal_type.pk]}
        serializer = InventoryTaskSerializer(task, data=data, partial=True)
        assert serializer.is_valid(), serializer.errors

    def test_update_scope_specific_without_specific_seals_in_data_uses_instance(self, user, department, seal_type, seal):
        task = self._create_task(user, department, seal_type, seal, scope_type='specific')
        data = {'name': '更新名称'}
        serializer = InventoryTaskSerializer(task, data=data, partial=True)
        assert serializer.is_valid(), serializer.errors

    def test_update_scope_specific_with_empty_specific_seals_and_no_instance(self, user, department, seal_type, seal):
        task = self._create_task(user, department, seal_type, seal, scope_type='specific')
        task.specific_seals.clear()
        data = {'scope_type': 'specific', 'specific_seals': []}
        serializer = InventoryTaskSerializer(task, data=data, partial=True)
        assert not serializer.is_valid()
        assert '指定印章盘点时，必须选择至少一枚印章' in str(serializer.errors)

    def test_update_scope_specific_with_specific_seals_in_data(self, user, department, seal_type, seal):
        task = self._create_task(user, department, seal_type, seal, scope_type='all')
        data = {'scope_type': 'specific', 'specific_seals': [seal.pk]}
        serializer = InventoryTaskSerializer(task, data=data, partial=True)
        assert serializer.is_valid(), serializer.errors

    def test_update_scope_type_uses_instance_when_not_in_data(self, user, department, seal_type, seal):
        task = self._create_task(user, department, seal_type, seal, scope_type='department')
        data = {'name': '更新名称'}
        serializer = InventoryTaskSerializer(task, data=data, partial=True)
        assert serializer.is_valid(), serializer.errors

    def test_update_no_instance_raises_on_bad_time(self):
        now = timezone.now()
        data = {
            'start_time': now + timedelta(days=1),
            'end_time': now,
        }
        serializer = InventoryTaskSerializer(data=data)
        with pytest.raises(drf_serializers.ValidationError, match='开始时间必须早于结束时间'):
            serializer.validate(data)

    def test_update_no_instance_no_start_end_time_no_error(self):
        data = {'name': '测试'}
        serializer = InventoryTaskSerializer(data=data)
        result = serializer.validate(data)
        assert result == data

    def test_update_both_start_and_end_time_provided_valid(self, user, department, seal_type, seal):
        task = self._create_task(user, department, seal_type, seal)
        now = timezone.now()
        data = {
            'start_time': now,
            'end_time': now + timedelta(days=5),
        }
        serializer = InventoryTaskSerializer(task, data=data, partial=True)
        assert serializer.is_valid(), serializer.errors

    def test_update_both_start_and_end_time_provided_invalid(self, user, department, seal_type, seal):
        task = self._create_task(user, department, seal_type, seal)
        now = timezone.now()
        data = {
            'start_time': now + timedelta(days=5),
            'end_time': now,
        }
        serializer = InventoryTaskSerializer(task, data=data, partial=True)
        assert not serializer.is_valid()
        assert '开始时间必须早于结束时间' in str(serializer.errors)


@pytest.mark.django_db
class TestApprovalActionCreateSerializer:

    def test_valid_approve_action(self):
        data = {'action': 'approve'}
        serializer = ApprovalActionCreateSerializer(data=data)
        assert serializer.is_valid(), serializer.errors

    def test_valid_reject_action(self):
        data = {'action': 'reject'}
        serializer = ApprovalActionCreateSerializer(data=data)
        assert serializer.is_valid(), serializer.errors

    def test_valid_return_action(self):
        data = {'action': 'return'}
        serializer = ApprovalActionCreateSerializer(data=data)
        assert serializer.is_valid(), serializer.errors

    def test_valid_transfer_action(self):
        data = {'action': 'transfer'}
        serializer = ApprovalActionCreateSerializer(data=data)
        assert serializer.is_valid(), serializer.errors

    def test_invalid_action_raises_error(self):
        data = {'action': 'invalid_action'}
        serializer = ApprovalActionCreateSerializer(data=data)
        assert not serializer.is_valid()
        assert 'action' in serializer.errors

    def test_missing_action_raises_error(self):
        data = {}
        serializer = ApprovalActionCreateSerializer(data=data)
        assert not serializer.is_valid()
        assert 'action' in serializer.errors

    def test_comment_optional(self):
        data = {'action': 'approve'}
        serializer = ApprovalActionCreateSerializer(data=data)
        assert serializer.is_valid(), serializer.errors
        assert 'comment' not in serializer.validated_data

    def test_comment_blank(self):
        data = {'action': 'approve', 'comment': ''}
        serializer = ApprovalActionCreateSerializer(data=data)
        assert serializer.is_valid(), serializer.errors

    def test_comment_with_value(self):
        data = {'action': 'approve', 'comment': '同意'}
        serializer = ApprovalActionCreateSerializer(data=data)
        assert serializer.is_valid(), serializer.errors
        assert serializer.validated_data['comment'] == '同意'

    def test_transfer_to_optional(self):
        data = {'action': 'approve'}
        serializer = ApprovalActionCreateSerializer(data=data)
        assert serializer.is_valid(), serializer.errors
        assert 'transfer_to' not in serializer.validated_data

    def test_transfer_to_with_value(self, user):
        data = {'action': 'transfer', 'transfer_to': user.pk}
        serializer = ApprovalActionCreateSerializer(data=data)
        assert serializer.is_valid(), serializer.errors
        assert serializer.validated_data['transfer_to'] == user.pk

    def test_all_fields_together(self, user):
        data = {
            'action': 'transfer',
            'comment': '转交给审批人',
            'transfer_to': user.pk,
        }
        serializer = ApprovalActionCreateSerializer(data=data)
        assert serializer.is_valid(), serializer.errors
        assert serializer.validated_data['action'] == 'transfer'
        assert serializer.validated_data['comment'] == '转交给审批人'
        assert serializer.validated_data['transfer_to'] == user.pk

    def test_empty_string_action_raises_error(self):
        data = {'action': ''}
        serializer = ApprovalActionCreateSerializer(data=data)
        assert not serializer.is_valid()
        assert 'action' in serializer.errors

    def test_numeric_action_raises_error(self):
        data = {'action': 123}
        serializer = ApprovalActionCreateSerializer(data=data)
        assert not serializer.is_valid()


@pytest.mark.django_db
class TestSealApplicationCreateSerializer:

    def _build_valid_data(self, seal, borrow_reason):
        return {
            'seal': seal.pk,
            'borrow_reason': borrow_reason.pk,
            'reason_detail': '签署合同需要使用公章',
            'expected_borrow_date': (timezone.now() + timedelta(days=1)).date(),
            'expected_return_date': (timezone.now() + timedelta(days=7)).date(),
        }

    def test_valid_data(self, seal, borrow_reason):
        data = self._build_valid_data(seal, borrow_reason)
        serializer = SealApplicationCreateSerializer(data=data)
        assert serializer.is_valid(), serializer.errors

    def test_missing_seal_raises_error(self, borrow_reason):
        data = {
            'borrow_reason': borrow_reason.pk,
            'reason_detail': '测试',
            'expected_borrow_date': (timezone.now() + timedelta(days=1)).date(),
            'expected_return_date': (timezone.now() + timedelta(days=7)).date(),
        }
        serializer = SealApplicationCreateSerializer(data=data)
        assert not serializer.is_valid()
        assert 'seal' in serializer.errors

    def test_missing_borrow_reason_raises_error(self, seal):
        data = {
            'seal': seal.pk,
            'reason_detail': '测试',
            'expected_borrow_date': (timezone.now() + timedelta(days=1)).date(),
            'expected_return_date': (timezone.now() + timedelta(days=7)).date(),
        }
        serializer = SealApplicationCreateSerializer(data=data)
        assert not serializer.is_valid()
        assert 'borrow_reason' in serializer.errors

    def test_missing_reason_detail_raises_error(self, seal, borrow_reason):
        data = self._build_valid_data(seal, borrow_reason)
        del data['reason_detail']
        serializer = SealApplicationCreateSerializer(data=data)
        assert not serializer.is_valid()
        assert 'reason_detail' in serializer.errors

    def test_missing_expected_borrow_date_raises_error(self, seal, borrow_reason):
        data = self._build_valid_data(seal, borrow_reason)
        del data['expected_borrow_date']
        serializer = SealApplicationCreateSerializer(data=data)
        assert not serializer.is_valid()
        assert 'expected_borrow_date' in serializer.errors

    def test_missing_expected_return_date_raises_error(self, seal, borrow_reason):
        data = self._build_valid_data(seal, borrow_reason)
        del data['expected_return_date']
        serializer = SealApplicationCreateSerializer(data=data)
        assert not serializer.is_valid()
        assert 'expected_return_date' in serializer.errors

    def test_invalid_seal_pk_raises_error(self, borrow_reason):
        data = {
            'seal': 99999,
            'borrow_reason': borrow_reason.pk,
            'reason_detail': '测试',
            'expected_borrow_date': (timezone.now() + timedelta(days=1)).date(),
            'expected_return_date': (timezone.now() + timedelta(days=7)).date(),
        }
        serializer = SealApplicationCreateSerializer(data=data)
        assert not serializer.is_valid()
        assert 'seal' in serializer.errors

    def test_invalid_borrow_reason_pk_raises_error(self, seal):
        data = {
            'seal': seal.pk,
            'borrow_reason': 99999,
            'reason_detail': '测试',
            'expected_borrow_date': (timezone.now() + timedelta(days=1)).date(),
            'expected_return_date': (timezone.now() + timedelta(days=7)).date(),
        }
        serializer = SealApplicationCreateSerializer(data=data)
        assert not serializer.is_valid()
        assert 'borrow_reason' in serializer.errors

    def test_validated_data_fields(self, seal, borrow_reason):
        data = self._build_valid_data(seal, borrow_reason)
        serializer = SealApplicationCreateSerializer(data=data)
        assert serializer.is_valid()
        validated = serializer.validated_data
        assert validated['seal'] == seal
        assert validated['borrow_reason'] == borrow_reason
        assert validated['reason_detail'] == '签署合同需要使用公章'
        assert validated['expected_borrow_date'] == data['expected_borrow_date']
        assert validated['expected_return_date'] == data['expected_return_date']

    def test_fields_only_include_create_fields(self):
        serializer = SealApplicationCreateSerializer()
        field_names = set(serializer.fields.keys())
        expected = {'seal', 'borrow_reason', 'reason_detail', 'expected_borrow_date', 'expected_return_date'}
        assert field_names == expected


@pytest.mark.django_db
class TestSealApplicationSerializer:

    def test_read_only_source_fields(self, user, department, seal, borrow_reason, approval_template, approval_node):
        application = SealApplication.objects.create(
            applicant=user,
            department=department,
            seal=seal,
            borrow_reason=borrow_reason,
            reason_detail='签署合同需要使用公章',
            expected_borrow_date=(timezone.now() + timedelta(days=1)).date(),
            expected_return_date=(timezone.now() + timedelta(days=7)).date(),
            approval_template=approval_template,
            current_node=approval_node,
            status='approving',
        )
        serializer = SealApplicationSerializer(application)
        data = serializer.data
        assert data['applicant_name'] == user.username
        assert data['department_name'] == department.name
        assert data['seal_name'] == seal.name
        assert data['seal_number'] == seal.number
        assert data['borrow_reason_name'] == borrow_reason.name

    def test_status_display_field(self, user, department, seal, borrow_reason):
        application = SealApplication.objects.create(
            applicant=user,
            department=department,
            seal=seal,
            borrow_reason=borrow_reason,
            reason_detail='测试',
            expected_borrow_date=(timezone.now() + timedelta(days=1)).date(),
            expected_return_date=(timezone.now() + timedelta(days=7)).date(),
            status='draft',
        )
        serializer = SealApplicationSerializer(application)
        data = serializer.data
        assert data['status_display'] == '草稿'

    def test_approval_template_name_field(self, user, department, seal, borrow_reason, approval_template):
        application = SealApplication.objects.create(
            applicant=user,
            department=department,
            seal=seal,
            borrow_reason=borrow_reason,
            reason_detail='测试',
            expected_borrow_date=(timezone.now() + timedelta(days=1)).date(),
            expected_return_date=(timezone.now() + timedelta(days=7)).date(),
            approval_template=approval_template,
            status='draft',
        )
        serializer = SealApplicationSerializer(application)
        data = serializer.data
        assert data['approval_template_name'] == approval_template.name

    def test_current_node_name_field(self, user, department, seal, borrow_reason, approval_template, approval_node):
        application = SealApplication.objects.create(
            applicant=user,
            department=department,
            seal=seal,
            borrow_reason=borrow_reason,
            reason_detail='测试',
            expected_borrow_date=(timezone.now() + timedelta(days=1)).date(),
            expected_return_date=(timezone.now() + timedelta(days=7)).date(),
            approval_template=approval_template,
            current_node=approval_node,
            status='approving',
        )
        serializer = SealApplicationSerializer(application)
        data = serializer.data
        assert data['current_node_name'] == approval_node.name

    def test_null_department_name(self, user, department, seal, borrow_reason):
        application = SealApplication.objects.create(
            applicant=user,
            department=None,
            seal=seal,
            borrow_reason=borrow_reason,
            reason_detail='测试',
            expected_borrow_date=(timezone.now() + timedelta(days=1)).date(),
            expected_return_date=(timezone.now() + timedelta(days=7)).date(),
            status='draft',
        )
        serializer = SealApplicationSerializer(application)
        data = serializer.data
        assert data.get('department_name') is None

    def test_null_approval_template_name(self, user, department, seal, borrow_reason):
        application = SealApplication.objects.create(
            applicant=user,
            department=department,
            seal=seal,
            borrow_reason=borrow_reason,
            reason_detail='测试',
            expected_borrow_date=(timezone.now() + timedelta(days=1)).date(),
            expected_return_date=(timezone.now() + timedelta(days=7)).date(),
            approval_template=None,
            status='draft',
        )
        serializer = SealApplicationSerializer(application)
        data = serializer.data
        assert data.get('approval_template_name') is None

    def test_null_current_node_name(self, user, department, seal, borrow_reason):
        application = SealApplication.objects.create(
            applicant=user,
            department=department,
            seal=seal,
            borrow_reason=borrow_reason,
            reason_detail='测试',
            expected_borrow_date=(timezone.now() + timedelta(days=1)).date(),
            expected_return_date=(timezone.now() + timedelta(days=7)).date(),
            current_node=None,
            status='draft',
        )
        serializer = SealApplicationSerializer(application)
        data = serializer.data
        assert data.get('current_node_name') is None

    def test_serializer_contains_expected_fields(self, user, department, seal, borrow_reason, approval_template, approval_node):
        application = SealApplication.objects.create(
            applicant=user,
            department=department,
            seal=seal,
            borrow_reason=borrow_reason,
            reason_detail='测试',
            expected_borrow_date=(timezone.now() + timedelta(days=1)).date(),
            expected_return_date=(timezone.now() + timedelta(days=7)).date(),
            approval_template=approval_template,
            current_node=approval_node,
            status='approving',
        )
        serializer = SealApplicationSerializer(application)
        expected_keys = {
            'id', 'applicant', 'applicant_name', 'department', 'department_name',
            'seal', 'seal_name', 'seal_number', 'borrow_reason', 'borrow_reason_name',
            'reason_detail', 'expected_borrow_date', 'expected_return_date',
            'actual_borrow_date', 'actual_return_date', 'approval_template',
            'approval_template_name', 'current_node', 'current_node_name',
            'status', 'status_display', 'submitted_at', 'created_at', 'updated_at',
        }
        assert set(serializer.data.keys()) == expected_keys

    def test_multiple_applications_serialization(self, user, department, seal, borrow_reason):
        app1 = SealApplication.objects.create(
            applicant=user,
            department=department,
            seal=seal,
            borrow_reason=borrow_reason,
            reason_detail='测试1',
            expected_borrow_date=(timezone.now() + timedelta(days=1)).date(),
            expected_return_date=(timezone.now() + timedelta(days=7)).date(),
            status='draft',
        )
        app2 = SealApplication.objects.create(
            applicant=user,
            department=department,
            seal=seal,
            borrow_reason=borrow_reason,
            reason_detail='测试2',
            expected_borrow_date=(timezone.now() + timedelta(days=2)).date(),
            expected_return_date=(timezone.now() + timedelta(days=8)).date(),
            status='approving',
        )
        serializer = SealApplicationSerializer([app1, app2], many=True)
        data = serializer.data
        assert len(data) == 2
        assert data[0]['reason_detail'] == '测试1'
        assert data[1]['reason_detail'] == '测试2'
