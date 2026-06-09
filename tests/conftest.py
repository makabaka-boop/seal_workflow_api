import pytest
from datetime import date, datetime, timedelta
from django.utils import timezone
from rest_framework.test import APIClient
from tests.models import (
    User, Department, Seal, SealType, BorrowReason,
    ApprovalTemplate, ApprovalNode, SealApplication,
    ApprovalRecord, ApprovalAction
)


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def department(db):
    return Department.objects.create(name='测试部门')


@pytest.fixture
def normal_user(db, department):
    user = User.objects.create_user(
        username='testuser',
        password='testpass123',
        email='uNQdp@NfrzDMt.aSW',
        department=department,
        is_admin=False,
        is_approver=False
    )
    return user


@pytest.fixture
def admin_user(db, department):
    user = User.objects.create_user(
        username='admin',
        password='adminpass123',
        email='IKdEC@w0XQKz0.qCJ',
        department=department,
        is_admin=True,
        is_approver=True
    )
    return user


@pytest.fixture
def approver_user(db, department):
    user = User.objects.create_user(
        username='approver',
        password='approverpass123',
        email='0OJZg9mC@t41x2pQ.x04',
        department=department,
        is_admin=False,
        is_approver=True
    )
    return user


@pytest.fixture
def another_approver(db):
    dept = Department.objects.create(name='另一个部门')
    user = User.objects.create_user(
        username='approver2',
        password='approver2pass',
        email='AtoB51r6@uI1G2X9M.DF5',
        department=dept,
        is_admin=False,
        is_approver=True
    )
    return user


@pytest.fixture
def seal_type(db):
    return SealType.objects.create(name='公章')


@pytest.fixture
def borrow_reason(db):
    return BorrowReason.objects.create(name='合同签订')


@pytest.fixture
def approval_template(db):
    template = ApprovalTemplate.objects.create(name='标准审批流程')
    return template


@pytest.fixture
def approval_node1(db, approval_template, approver_user):
    node = ApprovalNode.objects.create(
        approval_template=approval_template,
        name='部门主管审批',
        order=1,
        approval_type='sequential',
        timeout_hours=24,
        auto_action_on_timeout='none'
    )
    node.approvers.add(approver_user)
    return node


@pytest.fixture
def approval_node2(db, approval_template, admin_user):
    node = ApprovalNode.objects.create(
        approval_template=approval_template,
        name='管理员审批',
        order=2,
        approval_type='sequential',
        timeout_hours=0,
        auto_action_on_timeout='none'
    )
    node.approvers.add(admin_user)
    return node


@pytest.fixture
def countersign_node(db, approval_template, approver_user, another_approver):
    node = ApprovalNode.objects.create(
        approval_template=approval_template,
        name='会签节点',
        order=1,
        approval_type='countersign',
        timeout_hours=48,
        auto_action_on_timeout='approve'
    )
    node.approvers.add(approver_user, another_approver)
    return node


@pytest.fixture
def seal(db, seal_type, department, approval_template):
    return Seal.objects.create(
        name='公司公章',
        number='SEAL-001',
        seal_type=seal_type,
        department=department,
        status='active',
        approval_template=approval_template
    )


@pytest.fixture
def seal_without_template(db, seal_type, department):
    return Seal.objects.create(
        name='部门章',
        number='SEAL-002',
        seal_type=seal_type,
        department=department,
        status='active',
        approval_template=None
    )


@pytest.fixture
def draft_application(db, normal_user, department, seal, borrow_reason):
    app = SealApplication.objects.create(
        applicant=normal_user,
        department=department,
        seal=seal,
        borrow_reason=borrow_reason,
        reason_detail='用于签订销售合同',
        expected_borrow_date=date.today(),
        expected_return_date=date.today() + timedelta(days=3),
        status='draft'
    )
    return app


@pytest.fixture
def approving_application(db, normal_user, department, seal, borrow_reason, approval_node1):
    app = SealApplication.objects.create(
        applicant=normal_user,
        department=department,
        seal=seal,
        borrow_reason=borrow_reason,
        reason_detail='用于签订销售合同',
        expected_borrow_date=date.today(),
        expected_return_date=date.today() + timedelta(days=3),
        status='approving',
        current_node=approval_node1,
        approval_template=seal.approval_template,
        submitted_at=timezone.now()
    )
    return app


@pytest.fixture
def pending_record(db, approving_application, approval_node1):
    record = ApprovalRecord.objects.create(
        application=approving_application,
        node=approval_node1,
        status='pending',
        approvals_count=0,
        required_approvals=1
    )
    return record


@pytest.fixture
def borrowed_application(db, normal_user, department, seal, borrow_reason):
    seal.status = 'borrowed'
    seal.save()
    app = SealApplication.objects.create(
        applicant=normal_user,
        department=department,
        seal=seal,
        borrow_reason=borrow_reason,
        reason_detail='用于签订销售合同',
        expected_borrow_date=date.today(),
        expected_return_date=date.today() + timedelta(days=3),
        actual_borrow_date=date.today(),
        status='borrowed'
    )
    return app


@pytest.fixture
def returning_application(db, normal_user, department, seal, borrow_reason):
    seal.status = 'borrowed'
    seal.save()
    app = SealApplication.objects.create(
        applicant=normal_user,
        department=department,
        seal=seal,
        borrow_reason=borrow_reason,
        reason_detail='用于签订销售合同',
        expected_borrow_date=date.today(),
        expected_return_date=date.today() + timedelta(days=3),
        actual_borrow_date=date.today(),
        actual_return_date=date.today(),
        status='returning'
    )
    return app


@pytest.fixture
def authenticated_client(api_client, normal_user):
    api_client.force_authenticate(user=normal_user)
    return api_client


@pytest.fixture
def admin_client(api_client, admin_user):
    api_client.force_authenticate(user=admin_user)
    return api_client


@pytest.fixture
def approver_client(api_client, approver_user):
    api_client.force_authenticate(user=approver_user)
    return api_client
