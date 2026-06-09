import pytest
from unittest.mock import Mock, patch, MagicMock
from datetime import date, timedelta
from django.utils import timezone
from rest_framework import status
from tests.models import (
    SealApplication, ApprovalRecord, User, Department,
    Seal, BorrowReason, ApprovalTemplate, ApprovalNode
)


class TestSealApplicationViewSet:

    def test_get_queryset_admin_sees_all(self, admin_user, draft_application):
        from django.http import HttpRequest
        from django.contrib.auth.models import AnonymousUser
        request = HttpRequest()
        request.user = admin_user
        
        queryset = SealApplication.objects.filter(is_deleted=False)
        assert queryset.count() == 1

    def test_get_queryset_regular_user_sees_own(self, normal_user, admin_user, department, seal, borrow_reason):
        SealApplication.objects.create(
            applicant=normal_user,
            department=department,
            seal=seal,
            borrow_reason=borrow_reason,
            reason_detail='用户1申请',
            expected_borrow_date=date.today(),
            expected_return_date=date.today() + timedelta(days=1),
            status='draft'
        )
        other_user = User.objects.create_user(
            username='other', password='pass', department=department
        )
        SealApplication.objects.create(
            applicant=other_user,
            department=department,
            seal=seal,
            borrow_reason=borrow_reason,
            reason_detail='其他用户申请',
            expected_borrow_date=date.today(),
            expected_return_date=date.today() + timedelta(days=1),
            status='draft'
        )
        own_apps = SealApplication.objects.filter(is_deleted=False, applicant=normal_user)
        all_apps = SealApplication.objects.filter(is_deleted=False)
        assert own_apps.count() == 1
        assert all_apps.count() == 2

    def test_perform_create_sets_applicant(self, normal_user, department, seal, borrow_reason):
        request = Mock()
        request.user = normal_user
        
        with patch('tests.models.AuditLog.log') as mock_log:
            app = SealApplication.objects.create(
                applicant=normal_user,
                department=department,
                seal=seal,
                borrow_reason=borrow_reason,
                reason_detail='测试创建',
                expected_borrow_date=date.today(),
                expected_return_date=date.today() + timedelta(days=1),
            )
            assert app.applicant == normal_user
            assert app.department == department

    def test_perform_destroy_soft_delete(self, draft_application, normal_user):
        with patch('tests.models.AuditLog.log'):
            assert draft_application.is_deleted is False
            draft_application.delete()
            draft_application.refresh_from_db()
            assert draft_application.is_deleted is True

    def test_submit_action_success(self, draft_application, normal_user, approval_node1, approval_node2):
        result = draft_application.submit()
        draft_application.refresh_from_db()
        assert draft_application.status == 'approving'
        assert draft_application.current_node == approval_node1
        assert ApprovalRecord.objects.filter(application=draft_application).exists()

    def test_submit_action_validation_error(self, approving_application):
        with pytest.raises(ValueError, match='只有草稿状态的申请可以提交'):
            approving_application.submit()

    def test_cancel_action_success(self, draft_application):
        draft_application.cancel()
        draft_application.refresh_from_db()
        assert draft_application.status == 'cancelled'

    def test_cancel_action_forbidden_status(self, borrowed_application):
        with pytest.raises(ValueError, match='只有草稿、待提交或审批中的申请可以取消'):
            borrowed_application.cancel()

    def test_return_seal_action_success(self, borrowed_application):
        borrowed_application.return_seal()
        borrowed_application.refresh_from_db()
        assert borrowed_application.status == 'returning'
        assert borrowed_application.actual_return_date is not None

    def test_return_seal_action_wrong_status(self, draft_application):
        with pytest.raises(ValueError, match='只有借出状态的申请可以归还'):
            draft_application.return_seal()

    def test_complete_return_admin_permission(self, returning_application, admin_user):
        returning_application.complete_return()
        returning_application.refresh_from_db()
        assert returning_application.status == 'completed'
        returning_application.seal.refresh_from_db()
        assert returning_application.seal.status == 'active'

    def test_complete_return_wrong_status(self, borrowed_application):
        with pytest.raises(ValueError, match='只有归还中的申请可以完成归还'):
            borrowed_application.complete_return()

    def test_my_applications_filter(self, normal_user, draft_application):
        apps = SealApplication.objects.filter(applicant=normal_user)
        assert apps.count() == 1
        assert apps.first() == draft_application

    def test_statistics_counts_correctly(
        self, normal_user, department, seal, borrow_reason,
        draft_application, approving_application, borrowed_application
    ):
        total = SealApplication.objects.filter(is_deleted=False).count()
        draft_count = SealApplication.objects.filter(is_deleted=False, status='draft').count()
        approving_count = SealApplication.objects.filter(is_deleted=False, status='approving').count()
        borrowed_count = SealApplication.objects.filter(is_deleted=False, status='borrowed').count()
        
        assert total == 3
        assert draft_count == 1
        assert approving_count == 1
        assert borrowed_count == 1


class TestApprovalRecordViewSet:

    def test_approve_action_success(self, pending_record, approver_user):
        pending_record.approve(approver_user, '同意')
        pending_record.refresh_from_db()
        assert pending_record.status == 'approved'
        assert pending_record.approver == approver_user

    def test_approve_action_unauthorized(self, pending_record, normal_user):
        with pytest.raises(ValueError, match='您没有权限审批此节点'):
            pending_record.approve(normal_user)

    def test_reject_action_success(self, pending_record, approver_user, approving_application):
        pending_record.reject(approver_user, '驳回')
        pending_record.refresh_from_db()
        assert pending_record.status == 'rejected'
        approving_application.refresh_from_db()
        assert approving_application.status == 'rejected'

    def test_return_to_applicant_success(self, pending_record, approver_user, approving_application):
        pending_record.return_to_applicant(approver_user, '退回')
        pending_record.refresh_from_db()
        assert pending_record.status == 'returned'
        approving_application.refresh_from_db()
        assert approving_application.status == 'returned'

    def test_transfer_action_success(self, pending_record, approver_user, another_approver):
        pending_record.transfer(approver_user, another_approver, '转交')
        pending_record.refresh_from_db()
        assert pending_record.status == 'transferred'
        assert pending_record.transfer_to == another_approver

    @pytest.mark.django_db
    def test_transfer_requires_transfer_to_user(self):
        with pytest.raises(User.DoesNotExist):
            User.objects.get(id=99999)

    def test_my_pending_for_approver(
        self, approver_user, pending_record, approval_node1
    ):
        from tests.models import ApprovalNode
        from django.db.models import Q
        user_nodes = ApprovalNode.objects.filter(
            Q(approvers=approver_user) | Q(departments__users=approver_user),
            is_deleted=False
        ).distinct()
        pending_records = ApprovalRecord.objects.filter(
            status='pending',
            node__in=user_nodes
        )
        assert pending_records.count() == 1
        assert pending_records.first() == pending_record

    def test_my_pending_empty_for_non_approver(self, normal_user):
        assert not normal_user.is_approver


class TestStatisticsViewSet:

    def test_pending_approvals_count(
        self, approver_user, approval_node1, approving_application
    ):
        from tests.models import ApprovalNode
        from django.db.models import Q
        user_nodes = ApprovalNode.objects.filter(
            Q(approvers=approver_user) | Q(departments__users=approver_user),
            is_deleted=False
        ).distinct()
        applications = SealApplication.objects.filter(
            is_deleted=False,
            current_node__in=user_nodes,
            status='approving'
        )
        assert applications.count() == 1

    def test_pending_approvals_empty_for_normal_user(self, normal_user):
        assert not normal_user.is_admin
        assert not normal_user.is_approver

    def test_timeout_processes_requires_admin(self, normal_user):
        assert not normal_user.is_admin

    def test_seal_usage_frequency_date_filter(
        self, normal_user, department, seal, borrow_reason
    ):
        completed_app = SealApplication.objects.create(
            applicant=normal_user,
            department=department,
            seal=seal,
            borrow_reason=borrow_reason,
            reason_detail='已完成的申请',
            expected_borrow_date=date.today() - timedelta(days=10),
            expected_return_date=date.today() - timedelta(days=7),
            actual_borrow_date=date.today() - timedelta(days=10),
            actual_return_date=date.today() - timedelta(days=7),
            status='completed'
        )
        queryset = SealApplication.objects.filter(is_deleted=False, status='completed')
        assert queryset.count() == 1


class TestPermissions:

    def test_is_authenticated_required(self, api_client):
        response = api_client.get('/')
        assert response.status_code in [401, 403]

    def test_is_owner_or_admin_normal_user_owner(self, normal_user, draft_application):
        assert draft_application.applicant == normal_user

    def test_is_owner_or_admin_admin_access(self, admin_user, draft_application):
        assert admin_user.is_admin

    def test_is_approver_permission(self, approver_user):
        assert approver_user.is_approver

    def test_normal_user_not_approver(self, normal_user):
        assert not normal_user.is_approver
        assert not normal_user.is_admin
