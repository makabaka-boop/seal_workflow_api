from unittest.mock import patch, MagicMock, PropertyMock
from django.test import TestCase
from django.utils import timezone
from datetime import date, timedelta

from .base import BaseTestCase


class SealApplicationModelTest(BaseTestCase):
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
        )
        self.patcher.start()
        self.addCleanup(self.patcher.stop)

    def _create_application(self, status='draft', seal=None):
        from applications.models import SealApplication
        app = SealApplication()
        app.id = 1
        app.applicant_id = self.applicant.id
        app.department_id = self.department.id
        app.seal_id = seal.id if seal else self.seal.id
        app.seal = seal if seal else self.seal
        app.borrow_reason_id = self.borrow_reason.id
        app.reason_detail = '测试借用原因'
        app.expected_borrow_date = self.tomorrow
        app.expected_return_date = self.next_week
        app.status = status
        app.is_deleted = False
        app.approval_template = None
        app.current_node = None
        app.save = MagicMock()
        return app

    def test_soft_delete(self):
        app = self._create_application()
        app.delete()
        self.assertTrue(app.is_deleted)
        app.save.assert_called_once()

    def test_submit_draft_application_success(self):
        app = self._create_application(status='draft')
        
        with patch('applications.models.ApprovalRecord') as mock_approval_record:
            app.submit()
            
            self.assertEqual(app.status, 'approving')
            self.assertIsNotNone(app.submitted_at)
            self.assertEqual(app.approval_template, self.seal.approval_template)
            self.assertEqual(app.current_node, self.approval_node1)
            app.save.assert_called_once()
            mock_approval_record.objects.create.assert_called_once()
            call_args = mock_approval_record.objects.create.call_args
            self.assertEqual(call_args[1]['application'], app)
            self.assertEqual(call_args[1]['node'], self.approval_node1)
            self.assertEqual(call_args[1]['status'], 'pending')

    def test_submit_non_draft_application_fails(self):
        non_draft_statuses = ['pending', 'approving', 'approved', 'rejected', 
                              'borrowed', 'returning', 'completed', 'cancelled']
        
        for status in non_draft_statuses:
            app = self._create_application(status=status)
            with self.assertRaises(ValueError) as context:
                app.submit()
            self.assertEqual(str(context.exception), '只有草稿状态的申请可以提交')

    def test_submit_seal_without_approval_template_fails(self):
        seal_without_template = MagicMock()
        seal_without_template.approval_template = None
        app = self._create_application(status='draft', seal=seal_without_template)
        
        with self.assertRaises(ValueError) as context:
            app.submit()
        self.assertEqual(str(context.exception), '该印章未配置审批模板')

    def test_submit_approval_template_without_nodes_fails(self):
        empty_template = MagicMock()
        empty_template.nodes.filter.return_value.order_by.return_value.first.return_value = None
        seal_with_empty_template = MagicMock()
        seal_with_empty_template.approval_template = empty_template
        app = self._create_application(status='draft', seal=seal_with_empty_template)
        
        with self.assertRaises(ValueError) as context:
            app.submit()
        self.assertEqual(str(context.exception), '审批模板没有配置审批节点')

    def test_return_seal_success(self):
        app = self._create_application(status='borrowed')
        
        with patch('django.utils.timezone.now') as mock_now:
            mock_now.return_value = timezone.datetime(2024, 1, 15, tzinfo=timezone.utc)
            app.return_seal()
            
            self.assertEqual(app.status, 'returning')
            self.assertEqual(app.actual_return_date, date(2024, 1, 15))
            app.save.assert_called_once()

    def test_return_seal_non_borrowed_status_fails(self):
        non_borrowed_statuses = ['draft', 'pending', 'approving', 'approved', 
                                  'rejected', 'returning', 'completed', 'cancelled']
        
        for status in non_borrowed_statuses:
            app = self._create_application(status=status)
            with self.assertRaises(ValueError) as context:
                app.return_seal()
            self.assertEqual(str(context.exception), '只有借出状态的申请可以归还')

    def test_complete_return_success(self):
        app = self._create_application(status='returning')
        app.seal = MagicMock()
        app.seal.status = 'borrowed'
        app.seal.save = MagicMock()
        
        app.complete_return()
        
        self.assertEqual(app.status, 'completed')
        self.assertEqual(app.seal.status, 'active')
        app.seal.save.assert_called_once()
        app.save.assert_called_once()

    def test_complete_return_non_returning_status_fails(self):
        non_returning_statuses = ['draft', 'pending', 'approving', 'approved', 
                                   'rejected', 'borrowed', 'completed', 'cancelled']
        
        for status in non_returning_statuses:
            app = self._create_application(status=status)
            with self.assertRaises(ValueError) as context:
                app.complete_return()
            self.assertEqual(str(context.exception), '只有归还中的申请可以完成归还')

    def test_cancel_draft_application_success(self):
        app = self._create_application(status='draft')
        app.cancel()
        self.assertEqual(app.status, 'cancelled')
        app.save.assert_called_once()

    def test_cancel_pending_application_success(self):
        app = self._create_application(status='pending')
        app.cancel()
        self.assertEqual(app.status, 'cancelled')

    def test_cancel_approving_application_success(self):
        app = self._create_application(status='approving')
        app.cancel()
        self.assertEqual(app.status, 'cancelled')

    def test_cancel_other_statuses_fails(self):
        non_cancellable_statuses = ['approved', 'rejected', 'borrowed', 
                                     'returning', 'completed', 'closed']
        
        for status in non_cancellable_statuses:
            app = self._create_application(status=status)
            with self.assertRaises(ValueError) as context:
                app.cancel()
            self.assertEqual(str(context.exception), '只有草稿、待提交或审批中的申请可以取消')


class ApprovalRecordModelTest(BaseTestCase):
    def setUp(self):
        super().setUp()
        self.patcher = patch.multiple(
            'applications.models',
            SealApplication=MagicMock(),
            ApprovalNode=MagicMock(),
            User=MagicMock(),
        )
        self.patcher.start()
        self.addCleanup(self.patcher.stop)

    def _create_application(self, status='approving'):
        app = MagicMock()
        app.id = 1
        app.status = status
        app.seal = self.seal
        app.approval_template = self.approval_template
        app.current_node = self.approval_node1
        app.save = MagicMock()
        app.actual_borrow_date = None
        return app

    def _create_approval_record(self, node=None, status='pending', application=None):
        from applications.models import ApprovalRecord
        record = ApprovalRecord()
        record.id = 1
        record.application = application or self._create_application()
        record.node = node or self.approval_node1
        record.approver = None
        record.status = status
        record.comment = ''
        record.approvals_count = 0
        record.required_approvals = 1
        record.save = MagicMock()
        return record

    def test_save_countersign_node_sets_required_approvals(self):
        record = self._create_approval_record(node=self.countersign_node)
        record.save()
        self.assertEqual(record.required_approvals, 2)

    def test_save_sequential_node_keeps_default_required_approvals(self):
        record = self._create_approval_record(node=self.approval_node1)
        record.save()
        self.assertEqual(record.required_approvals, 1)

    def test_check_timeout_not_pending_returns_false(self):
        record = self._create_approval_record(status='approved')
        result = record.check_timeout()
        self.assertFalse(result)

    def test_check_timeout_zero_hours_returns_false(self):
        record = self._create_approval_record(node=self.approval_node2)
        result = record.check_timeout()
        self.assertFalse(result)

    def test_check_timeout_not_yet_timeout_returns_false(self):
        record = self._create_approval_record(node=self.approval_node1)
        record.created_at = timezone.now() - timedelta(hours=12)
        
        result = record.check_timeout()
        self.assertFalse(result)

    def test_check_timeout_expired_auto_approve(self):
        record = self._create_approval_record(node=self.approval_node1)
        record.created_at = timezone.now() - timedelta(hours=25)
        record._approve_node = MagicMock()
        
        result = record.check_timeout()
        
        self.assertTrue(result)
        self.assertEqual(record.status, 'timeout')
        self.assertIn('系统自动超时处理', record.comment)
        self.assertIsNotNone(record.approved_at)
        record.save.assert_called()
        record._approve_node.assert_called_once()

    def test_check_timeout_expired_auto_reject(self):
        reject_node = MagicMock()
        reject_node.timeout_hours = 24
        reject_node.auto_action_on_timeout = 'reject'
        reject_node.get_auto_action_on_timeout_display.return_value = '自动驳回'
        
        record = self._create_approval_record(node=reject_node)
        record.created_at = timezone.now() - timedelta(hours=25)
        
        result = record.check_timeout()
        
        self.assertTrue(result)
        self.assertEqual(record.status, 'timeout')
        self.assertEqual(record.application.status, 'rejected')
        record.application.save.assert_called_once()

    def test_check_timeout_expired_auto_close(self):
        close_node = MagicMock()
        close_node.timeout_hours = 24
        close_node.auto_action_on_timeout = 'close'
        close_node.get_auto_action_on_timeout_display.return_value = '自动关闭'
        
        record = self._create_approval_record(node=close_node)
        record.created_at = timezone.now() - timedelta(hours=25)
        
        result = record.check_timeout()
        
        self.assertTrue(result)
        self.assertEqual(record.status, 'timeout')
        self.assertEqual(record.application.status, 'closed')
        record.application.save.assert_called_once()

    def test_approve_success_sequential(self):
        record = self._create_approval_record()
        record._approve_node = MagicMock()
        
        with patch('applications.models.ApprovalAction') as mock_action:
            mock_action.objects.filter.return_value.exists.return_value = False
            
            record.approve(self.approver1, comment='同意申请')
            
            self.assertEqual(record.status, 'approved')
            self.assertEqual(record.approver, self.approver1)
            self.assertEqual(record.comment, '同意申请')
            self.assertEqual(record.approvals_count, 1)
            self.assertIsNotNone(record.approved_at)
            record.save.assert_called()
            mock_action.objects.create.assert_called_once()
            record._approve_node.assert_called_once()

    def test_approve_non_pending_status_fails(self):
        record = self._create_approval_record(status='approved')
        
        with self.assertRaises(ValueError) as context:
            record.approve(self.approver1)
        self.assertEqual(str(context.exception), '该审批节点已处理')

    def test_approve_not_approver_fails(self):
        record = self._create_approval_record()
        
        with self.assertRaises(ValueError) as context:
            record.approve(self.regular_user)
        self.assertEqual(str(context.exception), '您没有权限审批此节点')

    def test_approve_already_approved_fails(self):
        record = self._create_approval_record()
        
        with patch('applications.models.ApprovalAction') as mock_action:
            mock_action.objects.filter.return_value.exists.return_value = True
            
            with self.assertRaises(ValueError) as context:
                record.approve(self.approver1)
            self.assertEqual(str(context.exception), '您已经审批过此节点')

    def test_approve_countersign_partial_not_complete(self):
        record = self._create_approval_record(node=self.countersign_node)
        record.required_approvals = 2
        record._approve_node = MagicMock()
        
        with patch('applications.models.ApprovalAction') as mock_action:
            mock_action.objects.filter.return_value.exists.return_value = False
            
            record.approve(self.approver1, comment='同意')
            
            self.assertEqual(record.status, 'pending')
            self.assertEqual(record.approvals_count, 1)
            record._approve_node.assert_not_called()

    def test_approve_countersign_full_complete(self):
        record = self._create_approval_record(node=self.countersign_node)
        record.required_approvals = 2
        record.approvals_count = 1
        record._approve_node = MagicMock()
        
        with patch('applications.models.ApprovalAction') as mock_action:
            mock_action.objects.filter.return_value.exists.return_value = False
            
            record.approve(self.approver2, comment='同意')
            
            self.assertEqual(record.status, 'approved')
            self.assertEqual(record.approvals_count, 2)
            record._approve_node.assert_called_once()

    def test_reject_success(self):
        record = self._create_approval_record()
        
        with patch('applications.models.ApprovalAction') as mock_action:
            mock_action.objects.filter.return_value.exists.return_value = False
            
            record.reject(self.approver1, comment='资料不全')
            
            self.assertEqual(record.status, 'rejected')
            self.assertEqual(record.approver, self.approver1)
            self.assertEqual(record.comment, '资料不全')
            self.assertIsNotNone(record.approved_at)
            record.save.assert_called()
            mock_action.objects.create.assert_called_once()
            self.assertEqual(record.application.status, 'rejected')
            record.application.save.assert_called_once()

    def test_reject_non_pending_status_fails(self):
        record = self._create_approval_record(status='approved')
        
        with self.assertRaises(ValueError) as context:
            record.reject(self.approver1)
        self.assertEqual(str(context.exception), '该审批节点已处理')

    def test_return_to_applicant_success(self):
        record = self._create_approval_record()
        
        with patch('applications.models.ApprovalAction') as mock_action:
            mock_action.objects.filter.return_value.exists.return_value = False
            
            record.return_to_applicant(self.approver1, comment='请补充材料')
            
            self.assertEqual(record.status, 'returned')
            self.assertEqual(record.approver, self.approver1)
            self.assertEqual(record.comment, '请补充材料')
            self.assertIsNotNone(record.approved_at)
            record.save.assert_called()
            mock_action.objects.create.assert_called_once()
            self.assertEqual(record.application.status, 'returned')
            record.application.save.assert_called_once()

    def test_transfer_success(self):
        record = self._create_approval_record()
        
        with patch('applications.models.ApprovalAction') as mock_action:
            mock_action.objects.filter.return_value.exists.return_value = False
            
            record.transfer(self.approver1, self.approver2, comment='请你审批')
            
            self.assertEqual(record.status, 'transferred')
            self.assertEqual(record.approver, self.approver1)
            self.assertEqual(record.transfer_to, self.approver2)
            self.assertEqual(record.comment, '请你审批')
            self.assertIsNotNone(record.approved_at)
            record.save.assert_called()
            mock_action.objects.create.assert_called_once()

    def test_transfer_non_pending_status_fails(self):
        record = self._create_approval_record(status='approved')
        
        with self.assertRaises(ValueError) as context:
            record.transfer(self.approver1, self.approver2)
        self.assertEqual(str(context.exception), '该审批节点已处理')

    def test_approve_node_has_next_node(self):
        app = self._create_application()
        record = self._create_approval_record(application=app)
        
        next_nodes_mock = MagicMock()
        next_nodes_mock.exists.return_value = True
        next_nodes_mock.first.return_value = self.approval_node2
        next_nodes_mock.order_by.return_value = next_nodes_mock
        
        app.approval_template.nodes.filter.return_value = next_nodes_mock
        
        with patch('applications.models.ApprovalRecord') as mock_record_class:
            record._approve_node()
            
            self.assertEqual(app.current_node, self.approval_node2)
            app.save.assert_called_once()
            mock_record_class.objects.create.assert_called_once()
            create_args = mock_record_class.objects.create.call_args
            self.assertEqual(create_args[1]['application'], app)
            self.assertEqual(create_args[1]['node'], self.approval_node2)
            self.assertEqual(create_args[1]['status'], 'pending')

    def test_approve_node_last_node(self):
        app = self._create_application()
        app.seal = self.seal
        app.seal.status = 'active'
        app.seal.save = MagicMock()
        record = self._create_approval_record(application=app)
        
        next_nodes_mock = MagicMock()
        next_nodes_mock.exists.return_value = False
        next_nodes_mock.order_by.return_value = next_nodes_mock
        
        app.approval_template.nodes.filter.return_value = next_nodes_mock
        
        with patch('django.utils.timezone.now') as mock_now:
            mock_now.return_value = timezone.datetime(2024, 1, 10, tzinfo=timezone.utc)
            record._approve_node()
            
            self.assertEqual(app.status, 'borrowed')
            self.assertEqual(app.seal.status, 'borrowed')
            self.assertEqual(app.actual_borrow_date, date(2024, 1, 10))
            app.seal.save.assert_called_once()
            app.save.assert_called_once()
