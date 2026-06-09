"""Shared fixtures for the seal workflow tests.

Fixtures here build up a graph of objects (department, users, seals,
approval template/nodes, applications) so that individual tests can focus on
a single behaviour.
"""

import datetime

import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone

from seals.models import BorrowReason, Keeper, Seal, SealType
from users.models import Department
from workflow.models import ApprovalNode, ApprovalTemplate

from applications.models import ApprovalRecord, SealApplication


User = get_user_model()


# ---------------------------------------------------------------------------
# Users / departments
# ---------------------------------------------------------------------------
@pytest.fixture
def department(db):
    return Department.objects.create(name='法务部')


@pytest.fixture
def user(db, department):
    return User.objects.create_user(
        username='alice',
        password='pwd',
        department=department,
    )


@pytest.fixture
def admin_user(db, department):
    return User.objects.create_user(
        username='admin',
        password='pwd',
        department=department,
        is_admin=True,
    )


@pytest.fixture
def approver_user(db, department):
    return User.objects.create_user(
        username='approver',
        password='pwd',
        department=department,
        is_approver=True,
    )


@pytest.fixture
def another_approver(db, department):
    return User.objects.create_user(
        username='approver2',
        password='pwd',
        department=department,
        is_approver=True,
    )


# ---------------------------------------------------------------------------
# Seals / approval template
# ---------------------------------------------------------------------------
@pytest.fixture
def seal_type(db):
    return SealType.objects.create(name='公章')


@pytest.fixture
def approval_template(db):
    return ApprovalTemplate.objects.create(name='默认审批流程')


@pytest.fixture
def approval_node(db, approval_template, approver_user):
    node = ApprovalNode.objects.create(
        template=approval_template,
        name='法务审核',
        order=1,
        approval_type='sequential',
        timeout_hours=0,
        auto_action_on_timeout='close',
    )
    node.approvers.add(approver_user)
    return node


@pytest.fixture
def second_approval_node(db, approval_template, another_approver):
    node = ApprovalNode.objects.create(
        template=approval_template,
        name='总经理审批',
        order=2,
        approval_type='sequential',
        timeout_hours=0,
        auto_action_on_timeout='close',
    )
    node.approvers.add(another_approver)
    return node


@pytest.fixture
def seal(db, seal_type, department, approval_template):
    return Seal.objects.create(
        name='公司公章',
        number='SEAL-001',
        seal_type=seal_type,
        department=department,
        approval_template=approval_template,
        status='active',
    )


@pytest.fixture
def seal_without_template(db, seal_type, department):
    return Seal.objects.create(
        name='临时章',
        number='SEAL-002',
        seal_type=seal_type,
        department=department,
        approval_template=None,
        status='active',
    )


@pytest.fixture
def borrow_reason(db):
    return BorrowReason.objects.create(name='合同签署')


# ---------------------------------------------------------------------------
# Applications and approval records
# ---------------------------------------------------------------------------
@pytest.fixture
def draft_application(db, user, department, seal, borrow_reason):
    return SealApplication.objects.create(
        applicant=user,
        department=department,
        seal=seal,
        borrow_reason=borrow_reason,
        reason_detail='签署购销合同',
        expected_borrow_date=timezone.now().date(),
        expected_return_date=timezone.now().date() + datetime.timedelta(days=2),
        status='draft',
    )


@pytest.fixture
def approving_application(db, draft_application, approval_template, approval_node):
    draft_application.approval_template = approval_template
    draft_application.current_node = approval_node
    draft_application.status = 'approving'
    draft_application.submitted_at = timezone.now()
    draft_application.save()
    return draft_application


@pytest.fixture
def borrowed_application(db, approving_application, seal):
    approving_application.status = 'borrowed'
    approving_application.actual_borrow_date = timezone.now().date()
    approving_application.save()
    seal.status = 'borrowed'
    seal.save()
    return approving_application


@pytest.fixture
def returning_application(db, borrowed_application):
    borrowed_application.status = 'returning'
    borrowed_application.actual_return_date = timezone.now().date()
    borrowed_application.save()
    return borrowed_application


@pytest.fixture
def pending_record(db, approving_application, approval_node):
    return ApprovalRecord.objects.create(
        application=approving_application,
        node=approval_node,
        status='pending',
    )
