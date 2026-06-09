"""Unit tests for the seal workflow application's domain models.

Tests cover:
* ``SealApplication`` lifecycle: soft delete, submit, return, complete return,
  cancel.
* ``ApprovalRecord`` core flow: save side effects, approve, reject, return,
  transfer, timeout handling, multi-node sequencing.
* ``ApprovalAction`` string representation.
"""

import datetime
from unittest import mock

import pytest
from django.utils import timezone

from applications.models import (
    ApprovalAction,
    ApprovalRecord,
    SealApplication,
)


pytestmark = pytest.mark.django_db


# ---------------------------------------------------------------------------
# SealApplication.delete (soft delete)
# ---------------------------------------------------------------------------
class TestSealApplicationDelete:
    def test_soft_delete_sets_is_deleted_true(self, draft_application):
        draft_application.delete()
        draft_application.refresh_from_db()
        assert draft_application.is_deleted is True

    def test_soft_delete_does_not_remove_from_db(self, draft_application):
        pk = draft_application.pk
        draft_application.delete()
        assert SealApplication.objects.filter(pk=pk).exists()

    def test_soft_delete_on_non_draft_application(self, approving_application):
        approving_application.delete()
        approving_application.refresh_from_db()
        assert approving_application.is_deleted is True


# ---------------------------------------------------------------------------
# SealApplication.submit
# ---------------------------------------------------------------------------
class TestSealApplicationSubmit:
    def test_submit_happy_path(self, draft_application, approval_node):
        draft_application.submit()
        assert draft_application.status == 'approving'
        assert draft_application.submitted_at is not None
        assert draft_application.current_node == approval_node

    def test_submit_sets_approval_template_from_seal(
        self, draft_application, approval_template, approval_node
    ):
        draft_application.submit()
        assert draft_application.approval_template == approval_template

    def test_submit_creates_approval_record_for_first_node(
        self, draft_application, approval_node
    ):
        draft_application.submit()
        records = ApprovalRecord.objects.filter(application=draft_application)
        assert records.count() == 1
        record = records.first()
        assert record.node == approval_node
        assert record.status == 'pending'

    def test_submit_raises_if_status_not_draft(self, approving_application):
        with pytest.raises(ValueError, match='只有草稿状态的申请可以提交'):
            approving_application.submit()

    def test_submit_raises_if_seal_has_no_approval_template(
        self, db, user, department, seal_without_template, borrow_reason
    ):
        application = SealApplication.objects.create(
            applicant=user,
            department=department,
            seal=seal_without_template,
            borrow_reason=borrow_reason,
            reason_detail='测试',
            expected_borrow_date=timezone.now().date(),
            expected_return_date=timezone.now().date() + datetime.timedelta(days=1),
        )
        with pytest.raises(ValueError, match='该印章未配置审批模板'):
            application.submit()

    def test_submit_raises_if_approval_template_has_no_nodes(
        self, draft_application, approval_template
    ):
        approval_template.nodes.all().delete()
        with pytest.raises(ValueError, match='审批模板没有配置审批节点'):
            draft_application.submit()


# ---------------------------------------------------------------------------
# SealApplication.return_seal
# ---------------------------------------------------------------------------
class TestSealApplicationReturnSeal:
    def test_return_seal_happy_path(self, borrowed_application):
        borrowed_application.return_seal()
        assert borrowed_application.status == 'returning'
        assert borrowed_application.actual_return_date == timezone.now().date()

    def test_return_seal_raises_if_status_not_borrowed(self, approving_application):
        with pytest.raises(ValueError, match='只有借出状态的申请可以归还'):
            approving_application.return_seal()

    def test_return_seal_raises_if_already_returning(self, returning_application):
        with pytest.raises(ValueError, match='只有借出状态的申请可以归还'):
            returning_application.return_seal()


# ---------------------------------------------------------------------------
# SealApplication.complete_return
# ---------------------------------------------------------------------------
class TestSealApplicationCompleteReturn:
    def test_complete_return_happy_path(self, returning_application, seal):
        returning_application.complete_return()
        seal.refresh_from_db()
        assert returning_application.status == 'completed'
        assert seal.status == 'active'

    def test_complete_return_raises_if_status_not_returning(self, borrowed_application):
        with pytest.raises(ValueError, match='只有归还中的申请可以完成归还'):
            borrowed_application.complete_return()


# ---------------------------------------------------------------------------
# SealApplication.cancel
# ---------------------------------------------------------------------------
class TestSealApplicationCancel:
    def test_cancel_draft(self, draft_application):
        draft_application.cancel()
        assert draft_application.status == 'cancelled'

    def test_cancel_approving(self, approving_application):
        approving_application.cancel()
        assert approving_application.status == 'cancelled'

    @pytest.mark.parametrize('status', ['borrowed', 'returning', 'completed', 'rejected', 'cancelled'])
    def test_cancel_raises_for_invalid_status(self, draft_application, status):
        draft_application.status = status
        draft_application.save()
        with pytest.raises(ValueError, match='只有草稿、待提交或审批中的申请可以取消'):
            draft_application.cancel()


# ---------------------------------------------------------------------------
# ApprovalRecord.save side-effects
# ---------------------------------------------------------------------------
class TestApprovalRecordSave:
    def test_save_sets_required_approvals_for_countersign(
        self, approving_application, approval_node, approver_user, another_approver
    ):
        approval_node.approval_type = 'countersign'
        approval_node.save()
        approval_node.approvers.add(another_approver)

        record = ApprovalRecord.objects.create(
            application=approving_application,
            node=approval_node,
            status='pending',
        )
        assert record.required_approvals == 2

    def test_save_does_not_override_required_approvals_for_sequential(
        self, approving_application, approval_node
    ):
        record = ApprovalRecord.objects.create(
            application=approving_application,
            node=approval_node,
            status='pending',
        )
        assert record.required_approvals == 1


# ---------------------------------------------------------------------------
# ApprovalRecord.approve
# ---------------------------------------------------------------------------
class TestApprovalRecordApprove:
    def test_approve_happy_path_sequential(self, pending_record, approver_user):
        pending_record.approve(approver_user, comment='同意')
        assert pending_record.status == 'approved'
        assert pending_record.approver == approver_user
        assert pending_record.comment == '同意'
        assert pending_record.approved_at is not None
        assert ApprovalAction.objects.filter(
            record=pending_record, approver=approver_user, action='approved'
        ).count() == 1

    def test_approve_increments_approvals_count(self, pending_record, approver_user):
        pending_record.approve(approver_user, comment='同意')
        pending_record.refresh_from_db()
        # sequential nodes flip to 'approved' immediately, count gets incremented
        assert pending_record.approvals_count == 1

    def test_approve_marks_application_borrowed_when_last_node(
        self, pending_record, approver_user, approving_application, seal
    ):
        pending_record.approve(approver_user)
        approving_application.refresh_from_db()
        seal.refresh_from_db()
        assert approving_application.status == 'borrowed'
        assert seal.status == 'borrowed'
        assert approving_application.actual_borrow_date == timezone.now().date()

    def test_approve_advances_to_next_node(
        self,
        pending_record,
        approver_user,
        approving_application,
        second_approval_node,
    ):
        pending_record.approve(approver_user)
        approving_application.refresh_from_db()
        assert approving_application.current_node == second_approval_node
        assert approving_application.status == 'approving'
        assert ApprovalRecord.objects.filter(
            application=approving_application,
            node=second_approval_node,
            status='pending',
        ).exists()

    def test_approve_raises_if_status_not_pending(self, pending_record, approver_user):
        pending_record.status = 'approved'
        pending_record.save()
        with pytest.raises(ValueError, match='该审批节点已处理'):
            pending_record.approve(approver_user)

    def test_approve_raises_if_user_not_approver(self, pending_record, user):
        with pytest.raises(ValueError, match='您没有权限审批此节点'):
            pending_record.approve(user)

    def test_approve_raises_if_user_already_approved(self, pending_record, approver_user):
        ApprovalAction.objects.create(
            record=pending_record,
            approver=approver_user,
            action='approved',
        )
        with pytest.raises(ValueError, match='您已经审批过此节点'):
            pending_record.approve(approver_user)

    def test_countersign_requires_all_approvers(
        self,
        approving_application,
        approval_node,
        approver_user,
        another_approver,
    ):
        approval_node.approval_type = 'countersign'
        approval_node.save()
        approval_node.approvers.add(another_approver)

        record = ApprovalRecord.objects.create(
            application=approving_application,
            node=approval_node,
            status='pending',
        )

        record.approve(approver_user)
        record.refresh_from_db()
        assert record.status == 'pending'
        assert record.approvals_count == 1

        record.approve(another_approver)
        record.refresh_from_db()
        assert record.status == 'approved'
        assert record.approvals_count == 2


# ---------------------------------------------------------------------------
# ApprovalRecord.reject
# ---------------------------------------------------------------------------
class TestApprovalRecordReject:
    def test_reject_happy_path(
        self, pending_record, approver_user, approving_application
    ):
        pending_record.reject(approver_user, comment='不通过')
        approving_application.refresh_from_db()
        assert pending_record.status == 'rejected'
        assert pending_record.comment == '不通过'
        assert approving_application.status == 'rejected'
        assert ApprovalAction.objects.filter(
            record=pending_record, approver=approver_user, action='rejected'
        ).exists()

    def test_reject_raises_if_status_not_pending(self, pending_record, approver_user):
        pending_record.status = 'approved'
        pending_record.save()
        with pytest.raises(ValueError, match='该审批节点已处理'):
            pending_record.reject(approver_user)

    def test_reject_raises_if_user_not_approver(self, pending_record, user):
        with pytest.raises(ValueError, match='您没有权限审批此节点'):
            pending_record.reject(user)


# ---------------------------------------------------------------------------
# ApprovalRecord.return_to_applicant
# ---------------------------------------------------------------------------
class TestApprovalRecordReturnToApplicant:
    def test_return_to_applicant_happy_path(
        self, pending_record, approver_user, approving_application
    ):
        pending_record.return_to_applicant(approver_user, comment='请补充资料')
        approving_application.refresh_from_db()
        assert pending_record.status == 'returned'
        assert approving_application.status == 'returned'

    def test_return_raises_if_status_not_pending(self, pending_record, approver_user):
        pending_record.status = 'approved'
        pending_record.save()
        with pytest.raises(ValueError, match='该审批节点已处理'):
            pending_record.return_to_applicant(approver_user)

    def test_return_raises_if_user_not_approver(self, pending_record, user):
        with pytest.raises(ValueError, match='您没有权限审批此节点'):
            pending_record.return_to_applicant(user)


# ---------------------------------------------------------------------------
# ApprovalRecord.transfer
# ---------------------------------------------------------------------------
class TestApprovalRecordTransfer:
    def test_transfer_happy_path(self, pending_record, approver_user, another_approver):
        pending_record.transfer(approver_user, another_approver, comment='转给同事')
        assert pending_record.status == 'transferred'
        assert pending_record.transfer_to == another_approver
        assert ApprovalAction.objects.filter(
            record=pending_record,
            approver=approver_user,
            action='transferred',
            transfer_to=another_approver,
        ).exists()

    def test_transfer_raises_if_status_not_pending(
        self, pending_record, approver_user, another_approver
    ):
        pending_record.status = 'approved'
        pending_record.save()
        with pytest.raises(ValueError, match='该审批节点已处理'):
            pending_record.transfer(approver_user, another_approver)

    def test_transfer_raises_if_user_not_approver(self, pending_record, user, another_approver):
        with pytest.raises(ValueError, match='您没有权限审批此节点'):
            pending_record.transfer(user, another_approver)


# ---------------------------------------------------------------------------
# ApprovalRecord.check_timeout
# ---------------------------------------------------------------------------
class TestApprovalRecordCheckTimeout:
    def test_returns_false_if_status_not_pending(self, pending_record):
        pending_record.status = 'approved'
        pending_record.save()
        pending_record.node.timeout_hours = 1
        pending_record.node.save()
        assert pending_record.check_timeout() is False

    def test_returns_false_if_timeout_hours_is_zero(self, pending_record):
        pending_record.node.timeout_hours = 0
        pending_record.node.save()
        assert pending_record.check_timeout() is False

    def test_returns_false_if_not_yet_timed_out(self, pending_record):
        pending_record.node.timeout_hours = 24
        pending_record.node.save()
        assert pending_record.check_timeout() is False
        pending_record.refresh_from_db()
        assert pending_record.status == 'pending'

    def test_auto_approve_on_timeout(
        self,
        pending_record,
        approving_application,
        seal,
    ):
        pending_record.node.timeout_hours = 1
        pending_record.node.auto_action_on_timeout = 'approve'
        pending_record.node.save()
        # Force created_at into the past so the timeout has already elapsed.
        ApprovalRecord.objects.filter(pk=pending_record.pk).update(
            created_at=timezone.now() - datetime.timedelta(hours=2)
        )
        pending_record.refresh_from_db()

        assert pending_record.check_timeout() is True
        pending_record.refresh_from_db()
        approving_application.refresh_from_db()
        seal.refresh_from_db()
        assert pending_record.status == 'timeout'
        assert pending_record.approved_at is not None
        # Auto-approve advances past last node -> application borrowed.
        assert approving_application.status == 'borrowed'
        assert seal.status == 'borrowed'

    def test_auto_reject_on_timeout(
        self, pending_record, approving_application
    ):
        pending_record.node.timeout_hours = 1
        pending_record.node.auto_action_on_timeout = 'reject'
        pending_record.node.save()
        ApprovalRecord.objects.filter(pk=pending_record.pk).update(
            created_at=timezone.now() - datetime.timedelta(hours=2)
        )
        pending_record.refresh_from_db()

        assert pending_record.check_timeout() is True
        approving_application.refresh_from_db()
        assert approving_application.status == 'rejected'

    def test_auto_close_on_timeout(
        self, pending_record, approving_application
    ):
        pending_record.node.timeout_hours = 1
        pending_record.node.auto_action_on_timeout = 'close'
        pending_record.node.save()
        ApprovalRecord.objects.filter(pk=pending_record.pk).update(
            created_at=timezone.now() - datetime.timedelta(hours=2)
        )
        pending_record.refresh_from_db()

        assert pending_record.check_timeout() is True
        approving_application.refresh_from_db()
        assert approving_application.status == 'closed'


# ---------------------------------------------------------------------------
# ApprovalAction.__str__
# ---------------------------------------------------------------------------
class TestApprovalActionStr:
    def test_action_string_representation(self, pending_record, approver_user):
        action = ApprovalAction.objects.create(
            record=pending_record,
            approver=approver_user,
            action='approved',
            comment='ok',
        )
        assert str(action) == f'{approver_user.username} - 通过'


# ---------------------------------------------------------------------------
# Sanity test of __str__ helpers and external dependency mocking
# ---------------------------------------------------------------------------
class TestApplicationStringAndMockedDependency:
    def test_application_str(self, draft_application, user, seal):
        assert str(draft_application) == f'{user.username} - {seal.name}'

    def test_record_str(self, pending_record):
        # Status display falls back to the choice label.
        assert '待审批' in str(pending_record)

    def test_external_dependency_can_be_mocked(self, draft_application):
        """Demonstrate isolating side-effecting collaborators with mock."""
        with mock.patch.object(SealApplication, 'save', autospec=True) as patched_save:
            draft_application.cancel()
            assert patched_save.called
        # The in-memory object reflects the cancellation even though save was
        # short-circuited; this guards the call ordering inside cancel().
        assert draft_application.status == 'cancelled'
