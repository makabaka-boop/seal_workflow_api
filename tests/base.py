from unittest.mock import Mock, patch, MagicMock
from django.test import TestCase
from django.utils import timezone
from datetime import date, timedelta


class MockUser:
    def __init__(self, id=1, username='testuser', is_admin=False, is_approver=False, department=None):
        self.id = id
        self.username = username
        self.is_admin = is_admin
        self.is_approver = is_approver
        self.department = department
        self.is_authenticated = True

    def __eq__(self, other):
        if isinstance(other, MockUser):
            return self.id == other.id
        return False

    def __hash__(self):
        return hash(self.id)


class MockDepartment:
    def __init__(self, id=1, name='测试部门', is_deleted=False):
        self.id = id
        self.name = name
        self.is_deleted = is_deleted
        self.users = []


class MockSeal:
    def __init__(self, id=1, name='测试印章', number='SEAL001', status='active', 
                 approval_template=None, seal_type=None, department=None, keeper=None):
        self.id = id
        self.name = name
        self.number = number
        self.status = status
        self.approval_template = approval_template
        self.seal_type = seal_type
        self.department = department
        self.keeper = keeper


class MockSealType:
    def __init__(self, id=1, name='公章', is_deleted=False):
        self.id = id
        self.name = name
        self.is_deleted = is_deleted


class MockBorrowReason:
    def __init__(self, id=1, name='合同签署'):
        self.id = id
        self.name = name


class MockApprovalTemplate:
    def __init__(self, id=1, name='默认审批模板', nodes=None):
        self.id = id
        self.name = name
        self._nodes = nodes or []

    @property
    def nodes(self):
        mock_manager = Mock()
        mock_manager.filter.return_value.order_by.return_value.first.return_value = (
            self._nodes[0] if self._nodes else None
        )
        mock_manager.filter.return_value.order_by.return_value = self._nodes
        return mock_manager


class MockApprovalNode:
    def __init__(self, id=1, name='部门主管审批', order=1, approval_type='sequential',
                 timeout_hours=0, auto_action_on_timeout='approve', approvers=None,
                 departments=None, is_deleted=False):
        self.id = id
        self.name = name
        self.order = order
        self.approval_type = approval_type
        self.timeout_hours = timeout_hours
        self.auto_action_on_timeout = auto_action_on_timeout
        self._approvers = approvers or []
        self._departments = departments or []
        self.is_deleted = is_deleted

    def get_all_approvers(self):
        all_approvers = list(self._approvers)
        for dept in self._departments:
            all_approvers.extend(getattr(dept, 'users', []))
        return all_approvers

    def get_auto_action_on_timeout_display(self):
        display_map = {
            'approve': '自动通过',
            'reject': '自动驳回',
            'close': '自动关闭'
        }
        return display_map.get(self.auto_action_on_timeout, self.auto_action_on_timeout)


class MockKeeper:
    def __init__(self, id=1, user=None):
        self.id = id
        self.user = user


class BaseTestCase(TestCase):
    def setUp(self):
        self.today = date.today()
        self.tomorrow = self.today + timedelta(days=1)
        self.next_week = self.today + timedelta(days=7)

        self.department = MockDepartment(id=1, name='技术部')
        self.approver1 = MockUser(id=1, username='approver1', is_approver=True, department=self.department)
        self.approver2 = MockUser(id=2, username='approver2', is_approver=True, department=self.department)
        self.applicant = MockUser(id=3, username='applicant', department=self.department)
        self.admin_user = MockUser(id=4, username='admin', is_admin=True, department=self.department)
        self.regular_user = MockUser(id=5, username='regular', department=self.department)

        self.department.users = [self.approver1, self.approver2, self.applicant]

        self.seal_type = MockSealType(id=1, name='公章')
        self.keeper = MockKeeper(id=1, user=self.approver1)
        self.borrow_reason = MockBorrowReason(id=1, name='合同签署')

        self.approval_node1 = MockApprovalNode(
            id=1, name='部门主管审批', order=1, approval_type='sequential',
            approvers=[self.approver1], timeout_hours=24, auto_action_on_timeout='approve'
        )
        self.approval_node2 = MockApprovalNode(
            id=2, name='总经理审批', order=2, approval_type='sequential',
            approvers=[self.approver2], timeout_hours=0
        )
        self.countersign_node = MockApprovalNode(
            id=3, name='会签节点', order=1, approval_type='countersign',
            approvers=[self.approver1, self.approver2]
        )

        self.approval_template = MockApprovalTemplate(
            id=1, name='二级审批模板',
            nodes=[self.approval_node1, self.approval_node2]
        )

        self.seal = MockSeal(
            id=1, name='公司公章', number='GZ-001', status='active',
            approval_template=self.approval_template, seal_type=self.seal_type,
            department=self.department, keeper=self.keeper
        )

    def create_mock_queryset(self, items):
        mock_qs = MagicMock()
        mock_qs.__iter__ = lambda self: iter(items)
        mock_qs.__len__ = lambda self: len(items)
        mock_qs.filter.return_value = mock_qs
        mock_qs.exclude.return_value = mock_qs
        mock_qs.select_related.return_value = mock_qs
        mock_qs.prefetch_related.return_value = mock_qs
        mock_qs.annotate.return_value = mock_qs
        mock_qs.order_by.return_value = mock_qs
        mock_qs.distinct.return_value = mock_qs
        mock_qs.values.return_value = mock_qs
        mock_qs.all.return_value = mock_qs
        mock_qs.count.return_value = len(items)
        mock_qs.first.return_value = items[0] if items else None
        mock_qs.exists.return_value = len(items) > 0
        return mock_qs

    def patch_model(self, module_path, model_name, mock_instance):
        patcher = patch(f'{module_path}.{model_name}', return_value=mock_instance)
        mock = patcher.start()
        self.addCleanup(patcher.stop)
        return mock
