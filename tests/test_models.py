import pytest
from datetime import date, timedelta
from django.utils import timezone
from freezegun import freeze_time
from tests.models import (
    SealApplication, ApprovalRecord, ApprovalAction,
    ApprovalTemplate, ApprovalNode
)


@pytest.mark.django_db
class TestSealApplication:

    def test_application_str(self, draft_application):
        expected = f'{draft_application.applicant.username} - {draft_application.seal.name}'
        assert str(draft_application) == expected

    def test_soft_delete(self, draft_application):
        assert draft_application.is_deleted is False
        draft_application.delete()
        draft_application.refresh_from_db()
        assert draft_application.is_deleted is True

    def test_submit_success(self, draft_application, approval_node1, approval_node2):
        assert draft_application.status == 'draft'
        assert draft_application.current_node is None
        assert draft_application.submitted_at is None

        draft_application.submit()
        draft_application.refresh_from_db()

        assert draft_application.status == 'approving'
        assert draft_application.current_node == approval_node1
        assert draft_application.approval_template is not None
        assert draft_application.submitted_at is not None
        assert ApprovalRecord.objects.filter(
            application=draft_application,
            node=approval_node1,
            status='pending'
        ).exists()

    def test_submit_not_draft_raises_error(self, approving_application):
        with pytest.raises(ValueError, match='只有草稿状态的申请可以提交'):
            approving_application.submit()

    def test_submit_without_approval_template(self, draft_application, seal_without_template):
        draft_application.seal = seal_without_template
        draft_application.save()
        with pytest.raises(ValueError, match='该印章未配置审批模板'):
            draft_application.submit()

    def test_submit_without_nodes(self, draft_application):
        empty_template = ApprovalTemplate.objects.create(name='空模板')
        draft_application.seal.approval_template = empty_template
        draft_application.seal.save()
        with pytest.raises(ValueError, match='审批模板没有配置审批节点'):
            draft_application.submit()

    def test_return_seal_success(self, borrowed_application):
        assert borrowed_application.status == 'borrowed'
        assert borrowed_application.actual_return_date is None

        borrowed_application.return_seal()
        borrowed_application.refresh_from_db()

        assert borrowed_application.status == 'returning'
        assert borrowed_application.actual_return_date == date.today()

    def test_return_seal_wrong_status_raises_error(self, draft_application):
        with pytest.raises(ValueError, match='只有借出状态的申请可以归还'):
            draft_application.return_seal()

    def test_complete_return_success(self, returning_application):
        assert returning_application.status == 'returning'
        assert returning_application.seal.status == 'borrowed'

        returning_application.complete_return()
        returning_application.refresh_from_db()

        assert returning_application.status == 'completed'
        returning_application.seal.refresh_from_db()
        assert returning_application.seal.status == 'active'

    def test_complete_return_wrong_status_raises_error(self, borrowed_application):
        with pytest.raises(ValueError, match='只有归还中的申请可以完成归还'):
            borrowed_application.complete_return()

    @pytest.mark.parametrize('status', ['draft', 'pending', 'approving'])
    def test_cancel_allowed_statuses(self, draft_application, status):
        draft_application.status = status
        draft_application.save()
        draft_application.cancel()
        draft_application.refresh_from_db()
        assert draft_application.status == 'cancelled'

    @pytest.mark.parametrize('status', ['approved', 'rejected', 'returned', 'borrowed', 'returning', 'completed', 'closed'])
    def test_cancel_forbidden_statuses(self, draft_application, status):
        draft_application.status = status
        draft_application.save()
        with pytest.raises(ValueError, match='只有草稿、待提交或审批中的申请可以取消'):
            draft_application.cancel()


@pytest.mark.django_db
class TestApprovalRecord:

    def test_record_str(self, pending_record):
        expected = f'{pending_record.application} - {pending_record.node.name} - 待审批'
        assert str(pending_record) == expected

    def test_save_countersign_sets_required_approvals(
        self, approving_application, countersign_node, approver_user, another_approver
    ):
        record = ApprovalRecord(
            application=approving_application,
            node=countersign_node,
            status='pending'
        )
        record.save()
        assert record.required_approvals == 2

    def test_save_sequential_keeps_default_required(self, pending_record):
        assert pending_record.required_approvals == 1

    def test_check_timeout_no_timeout_configured(self, pending_record, approval_node1):
        approval_node1.timeout_hours = 0
        approval_node1.save()
        result = pending_record.check_timeout()
        assert result is False

    @freeze_time('2024-01-01 12:00:00')
    def test_check_timeout_not_yet_timeout(self, pending_record):
        pending_record.created_at = timezone.now()
        pending_record.save()
        with freeze_time('2024-01-02 11:00:00'):
            result = pending_record.check_timeout()
            assert result is False

    @freeze_time('2024-01-01 12:00:00')
    def test_check_timeout_auto_approve(self, pending_record, approval_node1):
        approval_node1.timeout_hours = 24
        approval_node1.auto_action_on_timeout = 'approve'
        approval_node1.save()
        pending_record.created_at = timezone.now()
        pending_record.save()
        with freeze_time('2024-01-02 13:00:00'):
            result = pending_record.check_timeout()
            assert result is True
            pending_record.refresh_from_db()
            assert pending_record.status == 'timeout'

    @freeze_time('2024-01-01 12:00:00')
    def test_check_timeout_auto_reject(self, pending_record, approval_node1, approving_application):
        approval_node1.timeout_hours = 24
        approval_node1.auto_action_on_timeout = 'reject'
        approval_node1.save()
        pending_record.created_at = timezone.now()
        pending_record.save()
        with freeze_time('2024-01-02 13:00:00'):
            result = pending_record.check_timeout()
            assert result is True
            approving_application.refresh_from_db()
            assert approving_application.status == 'rejected'

    @freeze_time('2024-01-01 12:00:00')
    def test_check_timeout_auto_close(self, pending_record, approval_node1, approving_application):
        approval_node1.timeout_hours = 24
        approval_node1.auto_action_on_timeout = 'close'
        approval_node1.save()
        pending_record.created_at = timezone.now()
        pending_record.save()
        with freeze_time('2024-01-02 13:00:00'):
            result = pending_record.check_timeout()
            assert result is True
            approving_application.refresh_from_db()
            assert approving_application.status == 'closed'

    def test_approve_sequential_success(
        self, pending_record, approver_user, approval_node1, approval_node2, approving_application
    ):
        assert pending_record.status == 'pending'
        assert pending_record.approvals_count == 0

        pending_record.approve(approver_user, '同意')
        pending_record.refresh_from_db()

        assert pending_record.status == 'approved'
        assert pending_record.approver == approver_user
        assert pending_record.comment == '同意'
        assert pending_record.approvals_count == 1
        assert pending_record.approved_at is not None
        assert ApprovalAction.objects.filter(
            record=pending_record,
            approver=approver_user,
            action='approved'
        ).exists()
        approving_application.refresh_from_db()
        assert approving_application.current_node == approval_node2
        assert ApprovalRecord.objects.filter(
            application=approving_application,
            node=approval_node2,
            status='pending'
        ).exists()

    def test_approve_final_node_completes_application(
        self, approving_application, approver_user, admin_user, approval_node1, seal
    ):
        ApprovalNode.objects.filter(approval_template=seal.approval_template, order=2).delete()
        pending_record = ApprovalRecord.objects.create(
            application=approving_application,
            node=approval_node1,
            status='pending'
        )
        seal.status = 'active'
        seal.save()
        pending_record.approve(approver_user, '同意')
        approving_application.refresh_from_db()
        seal.refresh_from_db()

        assert approving_application.status == 'borrowed'
        assert approving_application.actual_borrow_date == date.today()
        assert seal.status == 'borrowed'

    def test_approve_not_pending_raises_error(self, pending_record, approver_user):
        pending_record.status = 'approved'
        pending_record.save()
        with pytest.raises(ValueError, match='该审批节点已处理'):
            pending_record.approve(approver_user)

    def test_approve_unauthorized_user_raises_error(self, pending_record, normal_user):
        with pytest.raises(ValueError, match='您没有权限审批此节点'):
            pending_record.approve(normal_user)

    def test_approve_duplicate_raises_error(self, pending_record, approver_user):
        pending_record.approve(approver_user)
        pending_record.status = 'pending'
        pending_record.save()
        with pytest.raises(ValueError, match='您已经审批过此节点'):
            pending_record.approve(approver_user)

    def test_countersign_requires_all_approvals(
        self, approving_application, countersign_node, approver_user, another_approver
    ):
        approving_application.current_node = countersign_node
        approving_application.save()
        record = ApprovalRecord.objects.create(
            application=approving_application,
            node=countersign_node,
            status='pending'
        )
        record.approve(approver_user, '同意')
        record.refresh_from_db()
        assert record.status == 'pending'
        assert record.approvals_count == 1

        record.approve(another_approver, '同意')
        record.refresh_from_db()
        assert record.status == 'approved'
        assert record.approvals_count == 2

    def test_reject_success(self, pending_record, approver_user, approving_application):
        pending_record.reject(approver_user, '不同意')
        pending_record.refresh_from_db()
        approving_application.refresh_from_db()

        assert pending_record.status == 'rejected'
        assert pending_record.approver == approver_user
        assert pending_record.comment == '不同意'
        assert approving_application.status == 'rejected'
        assert ApprovalAction.objects.filter(
            record=pending_record,
            approver=approver_user,
            action='rejected'
        ).exists()

    def test_reject_not_pending_raises_error(self, pending_record, approver_user):
        pending_record.status = 'rejected'
        pending_record.save()
        with pytest.raises(ValueError, match='该审批节点已处理'):
            pending_record.reject(approver_user)

    def test_reject_unauthorized_raises_error(self, pending_record, normal_user):
        with pytest.raises(ValueError, match='您没有权限审批此节点'):
            pending_record.reject(normal_user)

    def test_return_to_applicant_success(self, pending_record, approver_user, approving_application):
        pending_record.return_to_applicant(approver_user, '请补充材料')
        pending_record.refresh_from_db()
        approving_application.refresh_from_db()

        assert pending_record.status == 'returned'
        assert pending_record.approver == approver_user
        assert pending_record.comment == '请补充材料'
        assert approving_application.status == 'returned'
        assert ApprovalAction.objects.filter(
            record=pending_record,
            approver=approver_user,
            action='returned'
        ).exists()

    def test_return_not_pending_raises_error(self, pending_record, approver_user):
        pending_record.status = 'returned'
        pending_record.save()
        with pytest.raises(ValueError, match='该审批节点已处理'):
            pending_record.return_to_applicant(approver_user)

    def test_transfer_success(self, pending_record, approver_user, another_approver):
        pending_record.transfer(approver_user, another_approver, '转交给你')
        pending_record.refresh_from_db()

        assert pending_record.status == 'transferred'
        assert pending_record.approver == approver_user
        assert pending_record.transfer_to == another_approver
        assert pending_record.comment == '转交给你'
        assert ApprovalAction.objects.filter(
            record=pending_record,
            approver=approver_user,
            transfer_to=another_approver,
            action='transferred'
        ).exists()

    def test_transfer_not_pending_raises_error(self, pending_record, approver_user, another_approver):
        pending_record.status = 'transferred'
        pending_record.save()
        with pytest.raises(ValueError, match='该审批节点已处理'):
            pending_record.transfer(approver_user, another_approver)


@pytest.mark.django_db
class TestApprovalAction:

    def test_action_str(self, pending_record, approver_user):
        action = ApprovalAction.objects.create(
            record=pending_record,
            approver=approver_user,
            action='approved',
            comment='同意'
        )
        assert str(action) == f'{approver_user.username} - 通过'
