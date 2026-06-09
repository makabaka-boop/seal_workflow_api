from unittest.mock import patch, MagicMock
from django.test import TestCase
from django.utils import timezone
from datetime import date, timedelta

from .base import BaseTestCase


class SealApplicationSerializerTest(BaseTestCase):
    def setUp(self):
        super().setUp()
        self.patcher = patch.multiple(
            'applications.models',
            User=MagicMock(),
            Department=MagicMock(),
            Seal=MagicMock(),
            BorrowReason=MagicMock(),
            ApprovalTemplate=MagicMock(),
            ApprovalNode=MagicMock(),
            ApprovalRecord=MagicMock(),
            ApprovalAction=MagicMock(),
        )
        self.patcher.start()
        self.addCleanup(self.patcher.stop)

    def _create_mock_application(self):
        app = MagicMock()
        app.id = 1
        app.applicant = self.applicant
        app.applicant.username = self.applicant.username
        app.department = self.department
        app.department.name = self.department.name
        app.seal = self.seal
        app.seal.name = self.seal.name
        app.seal.number = self.seal.number
        app.borrow_reason = self.borrow_reason
        app.borrow_reason.name = self.borrow_reason.name
        app.reason_detail = '测试借用原因'
        app.expected_borrow_date = self.tomorrow
        app.expected_return_date = self.next_week
        app.actual_borrow_date = None
        app.actual_return_date = None
        app.approval_template = self.approval_template
        app.approval_template.name = self.approval_template.name
        app.current_node = None
        app.status = 'draft'
        app.get_status_display.return_value = '草稿'
        app.submitted_at = None
        app.created_at = timezone.now()
        app.updated_at = timezone.now()
        return app

    def test_seal_application_serializer_read_fields(self):
        from applications.serializers import SealApplicationSerializer
        
        app = self._create_mock_application()
        serializer = SealApplicationSerializer(instance=app)
        
        data = serializer.data
        self.assertEqual(data['id'], 1)
        self.assertEqual(data['applicant_name'], 'applicant')
        self.assertEqual(data['department_name'], '技术部')
        self.assertEqual(data['seal_name'], '公司公章')
        self.assertEqual(data['seal_number'], 'GZ-001')
        self.assertEqual(data['borrow_reason_name'], '合同签署')
        self.assertEqual(data['status'], 'draft')
        self.assertEqual(data['status_display'], '草稿')
        self.assertIn('created_at', data)
        self.assertIn('updated_at', data)

    def test_seal_application_create_serializer_valid_data(self):
        from applications.serializers import SealApplicationCreateSerializer
        
        data = {
            'seal': 1,
            'borrow_reason': 1,
            'reason_detail': '测试借用原因',
            'expected_borrow_date': self.tomorrow.isoformat(),
            'expected_return_date': self.next_week.isoformat()
        }
        
        serializer = SealApplicationCreateSerializer(data=data)
        self.assertTrue(serializer.is_valid())
        self.assertEqual(serializer.validated_data['seal'], 1)
        self.assertEqual(serializer.validated_data['borrow_reason'], 1)
        self.assertEqual(serializer.validated_data['reason_detail'], '测试借用原因')

    def test_seal_application_create_serializer_missing_required_fields(self):
        from applications.serializers import SealApplicationCreateSerializer
        
        data = {
            'reason_detail': '测试借用原因'
        }
        
        serializer = SealApplicationCreateSerializer(data=data)
        self.assertFalse(serializer.is_valid())
        self.assertIn('seal', serializer.errors)
        self.assertIn('borrow_reason', serializer.errors)
        self.assertIn('expected_borrow_date', serializer.errors)
        self.assertIn('expected_return_date', serializer.errors)

    def test_seal_application_detail_serializer_includes_approval_records(self):
        from applications.serializers import SealApplicationDetailSerializer
        
        app = self._create_mock_application()
        app.approval_records.all.return_value = []
        
        serializer = SealApplicationDetailSerializer(instance=app)
        data = serializer.data
        
        self.assertIn('approval_records', data)
        self.assertIsInstance(data['approval_records'], list)


class ApprovalRecordSerializerTest(BaseTestCase):
    def setUp(self):
        super().setUp()
        self.patcher = patch.multiple(
            'applications.models',
            SealApplication=MagicMock(),
            ApprovalNode=MagicMock(),
            User=MagicMock(),
            ApprovalAction=MagicMock(),
        )
        self.patcher.start()
        self.addCleanup(self.patcher.stop)

    def _create_mock_approval_record(self):
        record = MagicMock()
        record.id = 1
        record.node = self.approval_node1
        record.node.name = self.approval_node1.name
        record.approver = self.approver1
        record.approver.username = self.approver1.username
        record.transfer_to = None
        record.status = 'pending'
        record.get_status_display.return_value = '待审批'
        record.comment = ''
        record.approvals_count = 0
        record.required_approvals = 1
        record.approved_at = None
        record.created_at = timezone.now()
        record.updated_at = timezone.now()
        record.actions.all.return_value = []
        return record

    def test_approval_record_serializer_read_fields(self):
        from applications.serializers import ApprovalRecordSerializer
        
        record = self._create_mock_approval_record()
        serializer = ApprovalRecordSerializer(instance=record)
        
        data = serializer.data
        self.assertEqual(data['id'], 1)
        self.assertEqual(data['node_name'], '部门主管审批')
        self.assertEqual(data['approver_name'], 'approver1')
        self.assertEqual(data['status'], 'pending')
        self.assertEqual(data['status_display'], '待审批')
        self.assertEqual(data['approvals_count'], 0)
        self.assertEqual(data['required_approvals'], 1)
        self.assertIn('actions', data)

    def test_approval_action_create_serializer_valid_approve(self):
        from applications.serializers import ApprovalActionCreateSerializer
        
        data = {
            'action': 'approve',
            'comment': '同意申请'
        }
        
        serializer = ApprovalActionCreateSerializer(data=data)
        self.assertTrue(serializer.is_valid())
        self.assertEqual(serializer.validated_data['action'], 'approve')
        self.assertEqual(serializer.validated_data['comment'], '同意申请')

    def test_approval_action_create_serializer_valid_transfer(self):
        from applications.serializers import ApprovalActionCreateSerializer
        
        data = {
            'action': 'transfer',
            'comment': '请你审批',
            'transfer_to': 2
        }
        
        serializer = ApprovalActionCreateSerializer(data=data)
        self.assertTrue(serializer.is_valid())
        self.assertEqual(serializer.validated_data['action'], 'transfer')
        self.assertEqual(serializer.validated_data['transfer_to'], 2)

    def test_approval_action_create_serializer_invalid_action(self):
        from applications.serializers import ApprovalActionCreateSerializer
        
        data = {
            'action': 'invalid_action',
            'comment': '测试'
        }
        
        serializer = ApprovalActionCreateSerializer(data=data)
        self.assertFalse(serializer.is_valid())
        self.assertIn('action', serializer.errors)


class InventoryTaskSerializerTest(BaseTestCase):
    def setUp(self):
        super().setUp()
        self.patcher = patch.multiple(
            'applications.models',
            User=MagicMock(),
            Department=MagicMock(),
            Seal=MagicMock(),
            SealType=MagicMock(),
            InventoryTask=MagicMock(),
            InventoryItem=MagicMock(),
        )
        self.patcher.start()
        self.addCleanup(self.patcher.stop)

    def test_inventory_task_create_serializer_valid_department_scope(self):
        from applications.serializers import InventoryTaskCreateSerializer
        
        start_time = timezone.now() + timedelta(days=1)
        end_time = timezone.now() + timedelta(days=7)
        
        data = {
            'name': '第一季度盘点',
            'scope_type': 'department',
            'departments': [1, 2],
            'responsible_person': 1,
            'start_time': start_time.isoformat(),
            'end_time': end_time.isoformat(),
            'remark': '季度常规盘点'
        }
        
        serializer = InventoryTaskCreateSerializer(data=data)
        is_valid = serializer.is_valid()
        if not is_valid:
            print(f"Serializer errors: {serializer.errors}")
        self.assertTrue(is_valid)

    def test_inventory_task_create_serializer_valid_seal_type_scope(self):
        from applications.serializers import InventoryTaskCreateSerializer
        
        start_time = timezone.now() + timedelta(days=1)
        end_time = timezone.now() + timedelta(days=7)
        
        data = {
            'name': '公章盘点',
            'scope_type': 'seal_type',
            'seal_types': [1, 2],
            'responsible_person': 1,
            'start_time': start_time.isoformat(),
            'end_time': end_time.isoformat()
        }
        
        serializer = InventoryTaskCreateSerializer(data=data)
        self.assertTrue(serializer.is_valid())

    def test_inventory_task_create_serializer_valid_specific_scope(self):
        from applications.serializers import InventoryTaskCreateSerializer
        
        start_time = timezone.now() + timedelta(days=1)
        end_time = timezone.now() + timedelta(days=7)
        
        data = {
            'name': '指定印章盘点',
            'scope_type': 'specific',
            'specific_seals': [1, 2, 3],
            'responsible_person': 1,
            'start_time': start_time.isoformat(),
            'end_time': end_time.isoformat()
        }
        
        serializer = InventoryTaskCreateSerializer(data=data)
        self.assertTrue(serializer.is_valid())

    def test_inventory_task_create_serializer_invalid_time_range(self):
        from applications.serializers import InventoryTaskCreateSerializer
        
        start_time = timezone.now() + timedelta(days=7)
        end_time = timezone.now() + timedelta(days=1)
        
        data = {
            'name': '测试盘点',
            'scope_type': 'department',
            'departments': [1],
            'responsible_person': 1,
            'start_time': start_time.isoformat(),
            'end_time': end_time.isoformat()
        }
        
        serializer = InventoryTaskCreateSerializer(data=data)
        self.assertFalse(serializer.is_valid())
        self.assertIn('non_field_errors', serializer.errors)
        self.assertIn('开始时间必须早于结束时间', str(serializer.errors))

    def test_inventory_task_create_serializer_department_scope_without_departments(self):
        from applications.serializers import InventoryTaskCreateSerializer
        
        start_time = timezone.now() + timedelta(days=1)
        end_time = timezone.now() + timedelta(days=7)
        
        data = {
            'name': '测试盘点',
            'scope_type': 'department',
            'departments': [],
            'responsible_person': 1,
            'start_time': start_time.isoformat(),
            'end_time': end_time.isoformat()
        }
        
        serializer = InventoryTaskCreateSerializer(data=data)
        self.assertFalse(serializer.is_valid())
        self.assertIn('non_field_errors', serializer.errors)
        self.assertIn('按部门盘点时，必须选择至少一个部门', str(serializer.errors))

    def test_inventory_task_create_serializer_seal_type_scope_without_seal_types(self):
        from applications.serializers import InventoryTaskCreateSerializer
        
        start_time = timezone.now() + timedelta(days=1)
        end_time = timezone.now() + timedelta(days=7)
        
        data = {
            'name': '测试盘点',
            'scope_type': 'seal_type',
            'seal_types': [],
            'responsible_person': 1,
            'start_time': start_time.isoformat(),
            'end_time': end_time.isoformat()
        }
        
        serializer = InventoryTaskCreateSerializer(data=data)
        self.assertFalse(serializer.is_valid())
        self.assertIn('non_field_errors', serializer.errors)
        self.assertIn('按印章类型盘点时，必须选择至少一个印章类型', str(serializer.errors))

    def test_inventory_task_create_serializer_specific_scope_without_seals(self):
        from applications.serializers import InventoryTaskCreateSerializer
        
        start_time = timezone.now() + timedelta(days=1)
        end_time = timezone.now() + timedelta(days=7)
        
        data = {
            'name': '测试盘点',
            'scope_type': 'specific',
            'specific_seals': [],
            'responsible_person': 1,
            'start_time': start_time.isoformat(),
            'end_time': end_time.isoformat()
        }
        
        serializer = InventoryTaskCreateSerializer(data=data)
        self.assertFalse(serializer.is_valid())
        self.assertIn('non_field_errors', serializer.errors)
        self.assertIn('指定印章盘点时，必须选择至少一枚印章', str(serializer.errors))

    def test_inventory_task_serializer_validate_update_valid(self):
        from applications.serializers import InventoryTaskSerializer
        
        instance = MagicMock()
        instance.start_time = timezone.now() + timedelta(days=1)
        instance.end_time = timezone.now() + timedelta(days=7)
        instance.scope_type = 'department'
        instance.departments.all.return_value = [MagicMock(id=1)]
        instance.seal_types.all.return_value = []
        instance.specific_seals.all.return_value = []
        
        data = {
            'name': '更新后的盘点任务',
            'start_time': (timezone.now() + timedelta(days=2)).isoformat(),
            'end_time': (timezone.now() + timedelta(days=8)).isoformat()
        }
        
        serializer = InventoryTaskSerializer(instance=instance, data=data, partial=True)
        self.assertTrue(serializer.is_valid())

    def test_inventory_item_check_serializer_valid(self):
        from applications.serializers import InventoryItemCheckSerializer
        
        data = {
            'status': 'normal',
            'description': '印章状态正常'
        }
        
        serializer = InventoryItemCheckSerializer(data=data)
        self.assertTrue(serializer.is_valid())

    def test_inventory_item_check_serializer_invalid_status(self):
        from applications.serializers import InventoryItemCheckSerializer
        
        data = {
            'status': 'invalid_status',
            'description': '测试'
        }
        
        serializer = InventoryItemCheckSerializer(data=data)
        self.assertFalse(serializer.is_valid())
        self.assertIn('status', serializer.errors)

    def test_inventory_item_confirm_serializer_valid(self):
        from applications.serializers import InventoryItemConfirmSerializer
        
        data = {
            'confirm_remark': '已确认异常情况'
        }
        
        serializer = InventoryItemConfirmSerializer(data=data)
        self.assertTrue(serializer.is_valid())
