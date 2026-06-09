import pytest
from datetime import date, timedelta
from django.utils import timezone
from django.contrib.auth import get_user_model

from users.models import Department
from seals.models import Seal, BorrowReason, SealType, Keeper
from workflow.models import ApprovalTemplate, ApprovalNode
from applications.models import SealApplication, ApprovalRecord

User = get_user_model()


@pytest.fixture
def department(db):
    return Department.objects.create(name='测试部门')


@pytest.fixture
def user(db, department):
    user = User.objects.create_user(
        username='testuser',
        password='testpass123',
        department=department
    )
    return user


@pytest.fixture
def admin_user(db, department):
    user = User.objects.create_user(
        username='admin',
        password='adminpass123',
        is_admin=True,
        department=department
    )
    return user


@pytest.fixture
def approver_user(db, department):
    user = User.objects.create_user(
        username='approver',
        password='approverpass123',
        is_approver=True,
        department=department
    )
    return user


@pytest.fixture
def another_approver(db, department):
    user = User.objects.create_user(
        username='approver2',
        password='approverpass123',
        is_approver=True,
        department=department
    )
    return user


@pytest.fixture
def seal_type(db):
    return SealType.objects.create(name='公章')


@pytest.fixture
def approval_template(db):
    return ApprovalTemplate.objects.create(name='印章借用审批模板')


@pytest.fixture
def approval_node(db, approval_template, approver_user):
    node = ApprovalNode.objects.create(
        name='部门经理审批',
        template=approval_template,
        order=1,
        approval_type='sequential',
        timeout_hours=24,
        auto_action_on_timeout='close'
    )
    node.approvers.add(approver_user)
    return node


@pytest.fixture
def second_approval_node(db, approval_template, another_approver):
    node = ApprovalNode.objects.create(
        name='总经理审批',
        template=approval_template,
        order=2,
        approval_type='sequential',
        timeout_hours=48,
        auto_action_on_timeout='reject'
    )
    node.approvers.add(another_approver)
    return node


@pytest.fixture
def seal(db, approval_template, department, seal_type):
    return Seal.objects.create(
        name='测试公章',
        number='SEAL-001',
        status='active',
        approval_template=approval_template,
        department=department,
        seal_type=seal_type
    )


@pytest.fixture
def seal_without_template(db, department, seal_type):
    return Seal.objects.create(
        name='无模板印章',
        number='SEAL-002',
        status='active',
        department=department,
        seal_type=seal_type
    )


@pytest.fixture
def borrow_reason(db):
    return BorrowReason.objects.create(name='合同签署')


@pytest.fixture
def draft_application(db, user, department, seal, borrow_reason):
    return SealApplication.objects.create(
        applicant=user,
        department=department,
        seal=seal,
        borrow_reason=borrow_reason,
        reason_detail='签署合同需要使用公章',
        expected_borrow_date=date.today() + timedelta(days=1),
        expected_return_date=date.today() + timedelta(days=7),
        status='draft'
    )


@pytest.fixture
def approving_application(db, user, department, seal, borrow_reason, approval_template, approval_node):
    application = SealApplication.objects.create(
        applicant=user,
        department=department,
        seal=seal,
        borrow_reason=borrow_reason,
        reason_detail='签署合同需要使用公章',
        expected_borrow_date=date.today() + timedelta(days=1),
        expected_return_date=date.today() + timedelta(days=7),
        approval_template=approval_template,
        current_node=approval_node,
        status='approving',
        submitted_at=timezone.now()
    )
    ApprovalRecord.objects.create(
        application=application,
        node=approval_node,
        status='pending'
    )
    return application


@pytest.fixture
def borrowed_application(db, user, department, seal, borrow_reason, approval_template, approval_node):
    application = SealApplication.objects.create(
        applicant=user,
        department=department,
        seal=seal,
        borrow_reason=borrow_reason,
        reason_detail='签署合同需要使用公章',
        expected_borrow_date=date.today(),
        expected_return_date=date.today() + timedelta(days=7),
        approval_template=approval_template,
        current_node=approval_node,
        status='borrowed',
        actual_borrow_date=date.today(),
        submitted_at=timezone.now() - timedelta(days=1)
    )
    seal.status = 'borrowed'
    seal.save()
    return application


@pytest.fixture
def returning_application(db, user, department, seal, borrow_reason, approval_template, approval_node):
    application = SealApplication.objects.create(
        applicant=user,
        department=department,
        seal=seal,
        borrow_reason=borrow_reason,
        reason_detail='签署合同需要使用公章',
        expected_borrow_date=date.today() - timedelta(days=7),
        expected_return_date=date.today(),
        approval_template=approval_template,
        current_node=approval_node,
        status='returning',
        actual_borrow_date=date.today() - timedelta(days=7),
        actual_return_date=date.today(),
        submitted_at=timezone.now() - timedelta(days=8)
    )
    return application


@pytest.fixture
def pending_record(db, approving_application, approval_node):
    return ApprovalRecord.objects.get(
        application=approving_application,
        node=approval_node
    )


@pytest.fixture
def api_client():
    from rest_framework.test import APIClient
    return APIClient()


@pytest.fixture
def authenticated_client(api_client, user):
    api_client.force_authenticate(user=user)
    return api_client


@pytest.fixture
def admin_client(api_client, admin_user):
    api_client.force_authenticate(user=admin_user)
    return api_client


@pytest.fixture
def approver_client(api_client, approver_user):
    api_client.force_authenticate(user=approver_user)
    return api_client
