import pytest
from datetime import date, timedelta
from django.utils import timezone

from applications.models import SealApplication, ApprovalRecord, ApprovalAction
from users.models import User, Department
from seals.models import Seal, BorrowReason, SealType
from workflow.models import ApprovalTemplate, ApprovalNode


@pytest.mark.django_db
class TestSealApplicationDelete:
    def test_soft_delete_sets_is_deleted_true(self, draft_application):
        assert draft_application.is_deleted is False
        draft_application.delete()
        draft_application.refresh_from_db()
        assert draft_application.is_deleted is True

    def test_soft_delete_does_not_remove_from_db(self, draft_application):
        app_id = draft_application.id
        draft_application.delete()
        assert SealApplication.objects.filter(id=app_id).exists()

    def test_soft_delete_on_non_draft_application(self, approving_application):
        approving_application.delete()
        approving_application.refresh_from_db()
        assert approving_application.is_deleted is True


@pytest.mark.django_db
class TestSealApplicationSubmit:
    def test_submit_happy_path(self, draft_application, approval_template, approval_node):
        draft_application.submit()
        draft_application.refresh_from_db()
        assert draft_application.status == 'approving'
        assert draft_application.approval_template == approval_template
        assert draft_application.current_node == approval_node
        assert draft_application.submitted_at is not None
        assert ApprovalRecord.objects.filter(
            application=draft_application,
            node=approval_node,
            status='pending'
        ).exists()

    def test_submit_raises_if_status_not_draft(self, approving_application):
        with pytest.raises(ValueError, match='只有草稿状态的申请可以提交'):
            approving_application.submit()

    def test_submit_raises_if_seal_has_no_approval_template(self, draft_application, seal_without_template):
        draft_application.seal = seal_without_template
        draft_application.save()
        with pytest.raises(ValueError, match='该印章未配置审批模板'):
            draft_application.submit()

    def test_submit_raises_if_approval_template_has_no_nodes(self, draft_application, approval_template):
        ApprovalNode.objects.filter(template=approval_template).update(is_deleted=True)
        with pytest.raises(ValueError, match='审批模板没有配置审批节点'):
            draft_application.submit()

    def test_submit_sets_approval_template_from_seal(self, draft_application, approval_template, approval_node):
        assert draft_application.approval_template is None
        draft_application.submit()
        draft_application.refresh_from_db()
        assert draft_application.approval_template == draft_application.seal.approval_template

    def test_submit_creates_approval_record_for_first_node(self, draft_application, approval_node):
        draft_application.submit()
        records = ApprovalRecord.objects.filter(application=draft_application)
        assert records.count() == 1
        assert records.first().node == approval_node
        assert records.first().status == 'pending'


@pytest.mark.django_db
class TestSealApplicationReturnSeal:
    def test_return_seal_happy_path(self, borrowed_application):
        borrowed_application.return_seal()
        borrowed_application.refresh_from_db()
        assert borrowed_application.status == 'returning'
        assert borrowed_application.actual_return_date == timezone.now().date()

    def test_return_seal_raises_if_status_not_borrowed(self, draft_application):
        with pytest.raises(ValueError, match='只有借出状态的申请可以归还'):
            draft_application.return_seal()

    def test_return_seal_raises_if_status_approving(self, approving_application):
        with pytest.raises(ValueError, match='只有借出状态的申请可以归还'):
            approving_application.return_seal()

    def test_return_seal_raises_if_status_returning(self, returning_application):
        with pytest.raises(ValueError, match='只有借出状态的申请可以归还'):
            returning_application.return_seal()


@pytest.mark.django_db
class TestSealApplicationCompleteReturn:
    def test_complete_return_happy_path(self, returning_application, seal):
        returning_application.complete_return()
        returning_application.refresh_from_db()
        seal.refresh_from_db()
        assert returning_application.status == 'completed'
        assert seal.status == 'active'

    def test_complete_return_raises_if_status_not_returning(self, draft_application):
        with pytest.raises(ValueError, match='只有归还中的申请可以完成归还'):
            draft_application.complete_return()

    def test_complete_return_raises_if_status_borrowed(self, borrowed_application):
        with pytest.raises(ValueError, match='只有归还中的申请可以完成归还'):
            borrowed_application.complete_return()

    def test_complete_return_raises_if_status_approving(self, approving_application):
        with pytest.raises(ValueError, match='只有归还中的申请可以完成归还'):
            approving_application.complete_return()


@pytest.mark.django_db
class TestSealApplicationCancel:
    def test_cancel_draft(self, draft_application):
        draft_application.cancel()
        draft_application.refresh_from_db()
        assert draft_application.status == 'cancelled'

    def test_cancel_pending(self, user, department, seal, borrow_reason):
        application = SealApplication.objects.create(
            applicant=user,
            department=department,
            seal=seal,
            borrow_reason=borrow_reason,
            reason_detail='test',
            expected_borrow_date=date.today() + timedelta(days=1),
            expected_return_date=date.today() + timedelta(days=7),
            status='pending'
        )
        application.cancel()
        application.refresh_from_db()
        assert application.status == 'cancelled'

    def test_cancel_approving(self, approving_application):
        approving_application.cancel()
        approving_application.refresh_from_db()
        assert approving_application.status == 'cancelled'

    def test_cancel_raises_if_status_borrowed(self, borrowed_application):
        with pytest.raises(ValueError, match='只有草稿、待提交或审批中的申请可以取消'):
            borrowed_application.cancel()

    def test_cancel_raises_if_status_completed(self, returning_application):
        returning_application.status = 'completed'
        returning_application.save()
        with pytest.raises(ValueError, match='只有草稿、待提交或审批中的申请可以取消'):
            returning_application.cancel()

    def test_cancel_raises_if_status_returning(self, returning_application):
        with pytest.raises(ValueError, match='只有草稿、待提交或审批中的申请可以取消'):
            returning_application.cancel()

    def test_cancel_raises_if_status_rejected(self, approving_application):
        approving_application.status = 'rejected'
        approving_application.save()
        with pytest.raises(ValueError, match='只有草稿、待提交或审批中的申请可以取消'):
            approving_application.cancel()

    def test_cancel_raises_if_status_already_cancelled(self, draft_application):
        draft_application.status = 'cancelled'
        draft_application.save()
        with pytest.raises(ValueError, match='只有草稿、待提交或审批中的申请可以取消'):
            draft_application.cancel()


@pytest.mark.django_db
class TestApprovalRecordSave:
    def test_save_sets_required_approvals_for_countersign(self, approving_application, approval_template, approver_user, another_approver):
        countersign_node = ApprovalNode.objects.create(
            name='会签节点',
            template=approval_template,
            order=3,
            approval_type='countersign',
            timeout_hours=0,
            auto_action_on_timeout='close'
        )
        countersign_node.approvers.add(approver_user, another_approver)
        record = ApprovalRecord(
            application=approving_application,
            node=countersign_node,
            status='pending'
        )
        record.save()
        assert record.required_approvals == 2

    def test_save_does_not_override_required_approvals_for_sequential(self, approving_application, approval_node):
        record = ApprovalRecord(
            application=approving_application,
            node=approval_node,
            status='pending'
        )
        record.save()
        assert record.required_approvals == 1

    def test_save_does_not_override_required_approvals_for_or_sign(self, approving_application, approval_template, approver_user, another_approver):
        or_sign_node = ApprovalNode.objects.create(
            name='或签节点',
            template=approval_template,
            order=3,
            approval_type='or_sign',
            timeout_hours=0,
            auto_action_on_timeout='close'
        )
        or_sign_node.approvers.add(approver_user, another_approver)
        record = ApprovalRecord(
            application=approving_application,
            node=or_sign_node,
            status='pending'
        )
        record.save()
        assert record.required_approvals == 1


@pytest.mark.django_db
class TestApprovalRecordApprove:
    def test_approve_happy_path(self, pending_record, approver_user):
        pending_record.approve(approver_user, '同意')
        pending_record.refresh_from_db()
        assert pending_record.status == 'approved'
        assert pending_record.approver == approver_user
        assert pending_record.comment == '同意'
        assert pending_record.approved_at is not None
        assert ApprovalAction.objects.filter(
            record=pending_record,
            approver=approver_user,
            action='approved'
        ).exists()

    def test_approve_increments_approvals_count(self, pending_record, approver_user):
        initial_count = pending_record.approvals_count
        pending_record.approve(approver_user)
        pending_record.refresh_from_db()
        assert pending_record.approvals_count == initial_count + 1

    def test_approve_raises_if_status_not_pending(self, pending_record, approver_user):
        pending_record.status = 'approved'
        pending_record.save()
        with pytest.raises(ValueError, match='该审批节点已处理'):
            pending_record.approve(approver_user)

    def test_approve_raises_if_approver_not_in_node(self, pending_record, user):
        with pytest.raises(ValueError, match='您没有权限审批此节点'):
            pending_record.approve(user)

    def test_approve_raises_if_approver_already_approved(self, pending_record, approver_user):
        pending_record.approve(approver_user, '同意')
        pending_record.status = 'pending'
        pending_record.save()
        with pytest.raises(ValueError, match='您已经审批过此节点'):
            pending_record.approve(approver_user, '再次同意')

    def test_approve_raises_if_approver_already_rejected(self, pending_record, approver_user):
        ApprovalAction.objects.create(
            record=pending_record,
            approver=approver_user,
            action='rejected',
            comment='驳回'
        )
        with pytest.raises(ValueError, match='您已经审批过此节点'):
            pending_record.approve(approver_user, '同意')

    def test_approve_sequential_moves_to_next_node(self, pending_record, second_approval_node, approver_user):
        pending_record.approve(approver_user, '同意')
        pending_record.application.refresh_from_db()
        assert pending_record.application.current_node == second_approval_node
        assert ApprovalRecord.objects.filter(
            application=pending_record.application,
            node=second_approval_node,
            status='pending'
        ).exists()

    def test_approve_last_node_marks_application_as_borrowed(self, pending_record, approver_user, seal):
        pending_record.approve(approver_user, '同意')
        pending_record.application.refresh_from_db()
        seal.refresh_from_db()
        assert pending_record.application.status == 'borrowed'
        assert seal.status == 'borrowed'
        assert pending_record.application.actual_borrow_date == timezone.now().date()

    def test_approve_countersign_requires_all_approvals(self, approving_application, approval_template, approver_user, another_approver):
        countersign_node = ApprovalNode.objects.create(
            name='会签节点',
            template=approval_template,
            order=3,
            approval_type='countersign',
            timeout_hours=0,
            auto_action_on_timeout='close'
        )
        countersign_node.approvers.add(approver_user, another_approver)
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


@pytest.mark.django_db
class TestApprovalRecordReject:
    def test_reject_happy_path(self, pending_record, approver_user):
        pending_record.reject(approver_user, '不同意')
        pending_record.refresh_from_db()
        assert pending_record.status == 'rejected'
        assert pending_record.approver == approver_user
        assert pending_record.comment == '不同意'
        assert pending_record.approved_at is not None
        assert ApprovalAction.objects.filter(
            record=pending_record,
            approver=approver_user,
            action='rejected'
        ).exists()

    def test_reject_sets_application_status_to_rejected(self, pending_record, approver_user):
        pending_record.reject(approver_user, '不同意')
        pending_record.application.refresh_from_db()
        assert pending_record.application.status == 'rejected'

    def test_reject_raises_if_status_not_pending(self, pending_record, approver_user):
        pending_record.status = 'approved'
        pending_record.save()
        with pytest.raises(ValueError, match='该审批节点已处理'):
            pending_record.reject(approver_user)

    def test_reject_raises_if_approver_not_in_node(self, pending_record, user):
        with pytest.raises(ValueError, match='您没有权限审批此节点'):
            pending_record.reject(user)


@pytest.mark.django_db
class TestApprovalRecordReturnToApplicant:
    def test_return_to_applicant_happy_path(self, pending_record, approver_user):
        pending_record.return_to_applicant(approver_user, '请补充材料')
        pending_record.refresh_from_db()
        assert pending_record.status == 'returned'
        assert pending_record.approver == approver_user
        assert pending_record.comment == '请补充材料'
        assert pending_record.approved_at is not None
        assert ApprovalAction.objects.filter(
            record=pending_record,
            approver=approver_user,
            action='returned'
        ).exists()

    def test_return_to_applicant_sets_application_status_to_returned(self, pending_record, approver_user):
        pending_record.return_to_applicant(approver_user)
        pending_record.application.refresh_from_db()
        assert pending_record.application.status == 'returned'

    def test_return_to_applicant_raises_if_status_not_pending(self, pending_record, approver_user):
        pending_record.status = 'approved'
        pending_record.save()
        with pytest.raises(ValueError, match='该审批节点已处理'):
            pending_record.return_to_applicant(approver_user)

    def test_return_to_applicant_raises_if_approver_not_in_node(self, pending_record, user):
        with pytest.raises(ValueError, match='您没有权限审批此节点'):
            pending_record.return_to_applicant(user)


@pytest.mark.django_db
class TestApprovalRecordTransfer:
    def test_transfer_happy_path(self, pending_record, approver_user, another_approver):
        pending_record.transfer(approver_user, another_approver, '转交审批')
        pending_record.refresh_from_db()
        assert pending_record.status == 'transferred'
        assert pending_record.approver == approver_user
        assert pending_record.transfer_to == another_approver
        assert pending_record.comment == '转交审批'
        assert pending_record.approved_at is not None
        assert ApprovalAction.objects.filter(
            record=pending_record,
            approver=approver_user,
            action='transferred',
            transfer_to=another_approver
        ).exists()

    def test_transfer_raises_if_status_not_pending(self, pending_record, approver_user, another_approver):
        pending_record.status = 'approved'
        pending_record.save()
        with pytest.raises(ValueError, match='该审批节点已处理'):
            pending_record.transfer(approver_user, another_approver)

    def test_transfer_raises_if_approver_not_in_node(self, pending_record, user, another_approver):
        with pytest.raises(ValueError, match='您没有权限审批此节点'):
            pending_record.transfer(user, another_approver)


@pytest.mark.django_db
class TestApprovalRecordCheckTimeout:
    def test_returns_false_if_status_not_pending(self, pending_record):
        pending_record.status = 'approved'
        pending_record.save()
        assert pending_record.check_timeout() is False

    def test_returns_false_if_timeout_hours_is_zero(self, pending_record, approval_template, approving_application):
        zero_timeout_node = ApprovalNode.objects.create(
            name='零超时节点',
            template=approval_template,
            order=10,
            approval_type='sequential',
            timeout_hours=0,
            auto_action_on_timeout='close'
        )
        record = ApprovalRecord.objects.create(
            application=approving_application,
            node=zero_timeout_node,
            status='pending'
        )
        assert record.check_timeout() is False

    def test_returns_true_and_auto_approves_on_timeout(self, approving_application, approval_template, approver_user, seal):
        timeout_node = ApprovalNode.objects.create(
            name='超时自动通过节点',
            template=approval_template,
            order=10,
            approval_type='sequential',
            timeout_hours=1,
            auto_action_on_timeout='approve'
        )
        timeout_node.approvers.add(approver_user)
        record = ApprovalRecord.objects.create(
            application=approving_application,
            node=timeout_node,
            status='pending'
        )
        ApprovalRecord.objects.filter(id=record.id).update(
            created_at=timezone.now() - timezone.timedelta(hours=2)
        )
        record.refresh_from_db()
        result = record.check_timeout()
        assert result is True
        record.refresh_from_db()
        assert record.status == 'timeout'
        approving_application.refresh_from_db()
        assert approving_application.status == 'borrowed'
        seal.refresh_from_db()
        assert seal.status == 'borrowed'

    def test_returns_true_and_auto_rejects_on_timeout(self, approving_application, approval_template):
        timeout_node = ApprovalNode.objects.create(
            name='超时自动驳回节点',
            template=approval_template,
            order=10,
            approval_type='sequential',
            timeout_hours=1,
            auto_action_on_timeout='reject'
        )
        record = ApprovalRecord.objects.create(
            application=approving_application,
            node=timeout_node,
            status='pending'
        )
        ApprovalRecord.objects.filter(id=record.id).update(
            created_at=timezone.now() - timezone.timedelta(hours=2)
        )
        record.refresh_from_db()
        result = record.check_timeout()
        assert result is True
        record.refresh_from_db()
        assert record.status == 'timeout'
        approving_application.refresh_from_db()
        assert approving_application.status == 'rejected'

    def test_returns_true_and_auto_closes_on_timeout(self, approving_application, approval_template):
        timeout_node = ApprovalNode.objects.create(
            name='超时自动关闭节点',
            template=approval_template,
            order=10,
            approval_type='sequential',
            timeout_hours=1,
            auto_action_on_timeout='close'
        )
        record = ApprovalRecord.objects.create(
            application=approving_application,
            node=timeout_node,
            status='pending'
        )
        ApprovalRecord.objects.filter(id=record.id).update(
            created_at=timezone.now() - timezone.timedelta(hours=2)
        )
        record.refresh_from_db()
        result = record.check_timeout()
        assert result is True
        record.refresh_from_db()
        assert record.status == 'timeout'
        approving_application.refresh_from_db()
        assert approving_application.status == 'closed'

    def test_returns_false_if_not_yet_timed_out(self, pending_record):
        pending_record.node.timeout_hours = 24
        pending_record.node.save()
        assert pending_record.check_timeout() is False

    def test_check_timeout_sets_comment(self, approving_application, approval_template):
        timeout_node = ApprovalNode.objects.create(
            name='超时节点',
            template=approval_template,
            order=10,
            approval_type='sequential',
            timeout_hours=1,
            auto_action_on_timeout='close'
        )
        record = ApprovalRecord.objects.create(
            application=approving_application,
            node=timeout_node,
            status='pending'
        )
        ApprovalRecord.objects.filter(id=record.id).update(
            created_at=timezone.now() - timezone.timedelta(hours=2)
        )
        record.refresh_from_db()
        record.check_timeout()
        record.refresh_from_db()
        assert '系统自动超时处理' in record.comment

    def test_check_timeout_sets_approved_at(self, approving_application, approval_template):
        timeout_node = ApprovalNode.objects.create(
            name='超时节点',
            template=approval_template,
            order=10,
            approval_type='sequential',
            timeout_hours=1,
            auto_action_on_timeout='close'
        )
        record = ApprovalRecord.objects.create(
            application=approving_application,
            node=timeout_node,
            status='pending'
        )
        ApprovalRecord.objects.filter(id=record.id).update(
            created_at=timezone.now() - timezone.timedelta(hours=2)
        )
        record.refresh_from_db()
        record.check_timeout()
        record.refresh_from_db()
        assert record.approved_at is not None


@pytest.mark.django_db
class TestApprovalRecordApproveNode:
    def test_approve_node_moves_to_next_node(self, pending_record, second_approval_node, approver_user):
        pending_record.approve(approver_user, '同意')
        application = pending_record.application
        application.refresh_from_db()
        assert application.current_node == second_approval_node
        new_record = ApprovalRecord.objects.get(
            application=application,
            node=second_approval_node
        )
        assert new_record.status == 'pending'

    def test_approve_node_marks_borrowed_if_last_node(self, pending_record, approver_user, seal):
        pending_record.approve(approver_user, '同意')
        application = pending_record.application
        application.refresh_from_db()
        assert application.status == 'borrowed'
        seal.refresh_from_db()
        assert seal.status == 'borrowed'
        assert application.actual_borrow_date == timezone.now().date()

    def test_approve_node_with_multiple_nodes_advances_sequentially(self, pending_record, second_approval_node, approver_user, another_approver, seal):
        pending_record.approve(approver_user, '同意')
        application = pending_record.application
        application.refresh_from_db()
        assert application.current_node == second_approval_node
        second_record = ApprovalRecord.objects.get(
            application=application,
            node=second_approval_node
        )
        second_record.approve(another_approver, '同意')
        application.refresh_from_db()
        seal.refresh_from_db()
        assert application.status == 'borrowed'
        assert seal.status == 'borrowed'


@pytest.mark.django_db
class TestApprovalActionStr:
    def test_str_returns_correct_string(self, pending_record, approver_user):
        action = ApprovalAction.objects.create(
            record=pending_record,
            approver=approver_user,
            action='approved',
            comment='同意'
        )
        assert str(action) == 'approver - 通过'

    def test_str_with_rejected_action(self, pending_record, approver_user):
        action = ApprovalAction.objects.create(
            record=pending_record,
            approver=approver_user,
            action='rejected',
            comment='不同意'
        )
        assert str(action) == 'approver - 驳回'

    def test_str_with_returned_action(self, pending_record, approver_user):
        action = ApprovalAction.objects.create(
            record=pending_record,
            approver=approver_user,
            action='returned',
            comment='退回'
        )
        assert str(action) == 'approver - 退回'

    def test_str_with_transferred_action(self, pending_record, approver_user, another_approver):
        action = ApprovalAction.objects.create(
            record=pending_record,
            approver=approver_user,
            action='transferred',
            transfer_to=another_approver,
            comment='转交'
        )
        assert str(action) == 'approver - 转交'
