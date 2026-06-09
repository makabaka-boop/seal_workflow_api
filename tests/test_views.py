import pytest
from datetime import date, timedelta
from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework import status

from applications.models import SealApplication, ApprovalRecord
from seals.models import Seal, BorrowReason, SealType
from workflow.models import ApprovalTemplate, ApprovalNode
from users.models import Department

User = get_user_model()


@pytest.mark.django_db
class TestSealApplicationList:
    def test_admin_sees_all_applications(self, admin_client, draft_application):
        response = admin_client.get('/applications/')
        assert response.status_code == status.HTTP_200_OK
        assert len(response.data) >= 1

    def test_regular_user_sees_own_applications_only(self, authenticated_client, user, draft_application):
        response = authenticated_client.get('/applications/')
        assert response.status_code == status.HTTP_200_OK
        for item in response.data:
            assert item['applicant'] == user.id

    def test_unauthenticated_user_gets_permission_denied(self, api_client):
        response = api_client.get('/applications/')
        assert response.status_code in [status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN]

    def test_approver_sees_own_and_pending(self, approver_client, approving_application):
        response = approver_client.get('/applications/')
        assert response.status_code == status.HTTP_200_OK
        assert len(response.data) >= 1

    def test_empty_list_for_user_with_no_applications(self, authenticated_client):
        response = authenticated_client.get('/applications/')
        assert response.status_code == status.HTTP_200_OK
        assert len(response.data) == 0


@pytest.mark.django_db
class TestSealApplicationCreate:
    def test_create_application_success(self, authenticated_client, user, seal, borrow_reason):
        data = {
            'seal': seal.id,
            'borrow_reason': borrow_reason.id,
            'reason_detail': '测试原因',
            'expected_borrow_date': str(date.today() + timedelta(days=1)),
            'expected_return_date': str(date.today() + timedelta(days=7)),
        }
        response = authenticated_client.post('/applications/', data)
        assert response.status_code == status.HTTP_201_CREATED
        assert SealApplication.objects.filter(
            applicant=user,
            seal=seal,
            borrow_reason=borrow_reason,
            reason_detail='测试原因'
        ).exists()

    def test_create_application_sets_applicant_and_department(self, authenticated_client, user, seal, borrow_reason):
        data = {
            'seal': seal.id,
            'borrow_reason': borrow_reason.id,
            'reason_detail': '测试',
            'expected_borrow_date': str(date.today() + timedelta(days=1)),
            'expected_return_date': str(date.today() + timedelta(days=7)),
        }
        response = authenticated_client.post('/applications/', data)
        assert response.status_code == status.HTTP_201_CREATED
        application = SealApplication.objects.filter(
            applicant=user,
            seal=seal
        ).first()
        assert application is not None
        assert application.applicant == user
        assert application.department == user.department

    def test_create_application_missing_required_field(self, authenticated_client, seal):
        data = {
            'seal': seal.id,
            'reason_detail': '测试',
        }
        response = authenticated_client.post('/applications/', data)
        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_create_application_unauthenticated(self, api_client, seal, borrow_reason):
        data = {
            'seal': seal.id,
            'borrow_reason': borrow_reason.id,
            'reason_detail': '测试',
            'expected_borrow_date': str(date.today() + timedelta(days=1)),
            'expected_return_date': str(date.today() + timedelta(days=7)),
        }
        response = api_client.post('/applications/', data)
        assert response.status_code in [status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN]


@pytest.mark.django_db
class TestSealApplicationRetrieve:
    def test_retrieve_application_success(self, authenticated_client, draft_application):
        response = authenticated_client.get(f'/applications/{draft_application.id}/')
        assert response.status_code == status.HTTP_200_OK
        assert response.data['id'] == draft_application.id

    def test_retrieve_includes_approval_records(self, authenticated_client, approving_application, pending_record):
        response = authenticated_client.get(f'/applications/{approving_application.id}/')
        assert response.status_code == status.HTTP_200_OK
        assert 'approval_records' in response.data
        assert len(response.data['approval_records']) >= 1

    def test_retrieve_nonexistent_application(self, authenticated_client):
        response = authenticated_client.get('/applications/99999/')
        assert response.status_code == status.HTTP_404_NOT_FOUND


@pytest.mark.django_db
class TestSealApplicationDestroy:
    def test_soft_delete_application(self, authenticated_client, draft_application):
        response = authenticated_client.delete(f'/applications/{draft_application.id}/')
        assert response.status_code == status.HTTP_204_NO_CONTENT
        draft_application.refresh_from_db()
        assert draft_application.is_deleted is True

    def test_deleted_application_not_in_list(self, authenticated_client, draft_application):
        authenticated_client.delete(f'/applications/{draft_application.id}/')
        response = authenticated_client.get('/applications/')
        ids = [item['id'] for item in response.data]
        assert draft_application.id not in ids


@pytest.mark.django_db
class TestSealApplicationSubmit:
    def test_submit_draft_application(self, authenticated_client, draft_application, approval_node):
        response = authenticated_client.post(f'/applications/{draft_application.id}/submit/')
        assert response.status_code == status.HTTP_200_OK
        draft_application.refresh_from_db()
        assert draft_application.status == 'approving'

    def test_submit_non_draft_application_returns_400(self, authenticated_client, approving_application):
        response = authenticated_client.post(f'/applications/{approving_application.id}/submit/')
        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_submit_application_without_template_returns_400(self, authenticated_client, seal_without_template, borrow_reason, department, user):
        application = SealApplication.objects.create(
            applicant=user,
            department=department,
            seal=seal_without_template,
            borrow_reason=borrow_reason,
            reason_detail='无模板',
            expected_borrow_date=date.today() + timedelta(days=1),
            expected_return_date=date.today() + timedelta(days=7),
            status='draft'
        )
        response = authenticated_client.post(f'/applications/{application.id}/submit/')
        assert response.status_code == status.HTTP_400_BAD_REQUEST


@pytest.mark.django_db
class TestSealApplicationCancel:
    def test_cancel_draft_application(self, authenticated_client, draft_application):
        response = authenticated_client.post(f'/applications/{draft_application.id}/cancel/')
        assert response.status_code == status.HTTP_200_OK
        draft_application.refresh_from_db()
        assert draft_application.status == 'cancelled'

    def test_cancel_approving_application(self, authenticated_client, approving_application):
        response = authenticated_client.post(f'/applications/{approving_application.id}/cancel/')
        assert response.status_code == status.HTTP_200_OK
        approving_application.refresh_from_db()
        assert approving_application.status == 'cancelled'

    def test_cancel_borrowed_application_returns_400(self, authenticated_client, borrowed_application):
        response = authenticated_client.post(f'/applications/{borrowed_application.id}/cancel/')
        assert response.status_code == status.HTTP_400_BAD_REQUEST


@pytest.mark.django_db
class TestSealApplicationReturnSeal:
    def test_return_seal_borrowed_application(self, authenticated_client, borrowed_application):
        response = authenticated_client.post(f'/applications/{borrowed_application.id}/return_seal/')
        assert response.status_code == status.HTTP_200_OK
        borrowed_application.refresh_from_db()
        assert borrowed_application.status == 'returning'

    def test_return_seal_non_borrowed_returns_400(self, authenticated_client, draft_application):
        response = authenticated_client.post(f'/applications/{draft_application.id}/return_seal/')
        assert response.status_code == status.HTTP_400_BAD_REQUEST


@pytest.mark.django_db
class TestSealApplicationCompleteReturn:
    def test_admin_complete_return(self, admin_client, returning_application):
        response = admin_client.post(f'/applications/{returning_application.id}/complete_return/')
        assert response.status_code == status.HTTP_200_OK
        returning_application.refresh_from_db()
        assert returning_application.status == 'completed'

    def test_non_admin_complete_return_returns_403(self, admin_client, returning_application, user, department, seal, borrow_reason, approval_template, approval_node):
        application = SealApplication.objects.create(
            applicant=user,
            department=department,
            seal=seal,
            borrow_reason=borrow_reason,
            reason_detail='测试',
            expected_borrow_date=date.today() - timedelta(days=7),
            expected_return_date=date.today(),
            approval_template=approval_template,
            current_node=approval_node,
            status='returning',
            actual_borrow_date=date.today() - timedelta(days=7),
            actual_return_date=date.today(),
            submitted_at=timezone.now() - timedelta(days=8)
        )
        from rest_framework.test import APIClient
        client = APIClient()
        client.force_authenticate(user=user)
        response = client.post(f'/applications/{application.id}/complete_return/')
        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_complete_return_non_returning_returns_400(self, admin_client, draft_application):
        response = admin_client.post(f'/applications/{draft_application.id}/complete_return/')
        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_approver_cannot_complete_return(self, admin_client, approver_user, department, seal, borrow_reason, approval_template, approval_node):
        application = SealApplication.objects.create(
            applicant=approver_user,
            department=department,
            seal=seal,
            borrow_reason=borrow_reason,
            reason_detail='测试',
            expected_borrow_date=date.today() - timedelta(days=7),
            expected_return_date=date.today(),
            approval_template=approval_template,
            current_node=approval_node,
            status='returning',
            actual_borrow_date=date.today() - timedelta(days=7),
            actual_return_date=date.today(),
            submitted_at=timezone.now() - timedelta(days=8)
        )
        from rest_framework.test import APIClient
        client = APIClient()
        client.force_authenticate(user=approver_user)
        response = client.post(f'/applications/{application.id}/complete_return/')
        assert response.status_code == status.HTTP_403_FORBIDDEN


@pytest.mark.django_db
class TestSealApplicationMyApplications:
    def test_my_applications_returns_own_only(self, authenticated_client, user, draft_application):
        response = authenticated_client.get('/applications/my_applications/')
        assert response.status_code == status.HTTP_200_OK
        for item in response.data:
            assert item['applicant'] == user.id

    def test_my_applications_empty_for_new_user(self, admin_client):
        response = admin_client.get('/applications/my_applications/')
        assert response.status_code == status.HTTP_200_OK
        assert len(response.data) == 0


@pytest.mark.django_db
class TestSealApplicationPendingApprovals:
    def test_pending_approvals_for_approver(self, approver_client, approving_application):
        response = approver_client.get('/applications/pending_approvals/')
        assert response.status_code == status.HTTP_200_OK
        assert len(response.data) >= 1

    def test_pending_approvals_empty_for_non_approver(self, authenticated_client):
        response = authenticated_client.get('/applications/pending_approvals/')
        assert response.status_code == status.HTTP_200_OK
        assert response.data == []

    def test_pending_approvals_for_admin(self, admin_client, approving_application):
        response = admin_client.get('/applications/pending_approvals/')
        assert response.status_code == status.HTTP_200_OK


@pytest.mark.django_db
class TestSealApplicationStatistics:
    def test_statistics_returns_counts(self, authenticated_client, draft_application):
        response = authenticated_client.get('/applications/statistics/')
        assert response.status_code == status.HTTP_200_OK
        assert 'total' in response.data
        assert 'draft' in response.data
        assert 'approving' in response.data
        assert 'borrowed' in response.data
        assert 'returning' in response.data
        assert 'completed' in response.data
        assert 'rejected' in response.data
        assert 'returned' in response.data
        assert 'cancelled' in response.data
        assert 'closed' in response.data

    def test_statistics_counts_match_applications(self, authenticated_client, draft_application):
        response = authenticated_client.get('/applications/statistics/')
        assert response.data['total'] >= 1
        assert response.data['draft'] >= 1

    def test_statistics_empty_when_no_applications(self, admin_client):
        response = admin_client.get('/applications/statistics/')
        assert response.status_code == status.HTTP_200_OK
        assert response.data['total'] == 0


@pytest.mark.django_db
class TestApprovalRecordApprove:
    def test_approve_pending_record(self, approver_client, pending_record, approver_user):
        response = approver_client.post(f'/approvals/{pending_record.id}/approve/')
        assert response.status_code == status.HTTP_200_OK
        pending_record.refresh_from_db()
        assert pending_record.status == 'approved'

    def test_approve_with_comment(self, approver_client, pending_record):
        response = approver_client.post(f'/approvals/{pending_record.id}/approve/', {'comment': '同意'})
        assert response.status_code == status.HTTP_200_OK

    def test_approve_already_processed_returns_400(self, approver_client, pending_record, approver_user):
        pending_record.approve(approver_user, '同意')
        response = approver_client.post(f'/approvals/{pending_record.id}/approve/')
        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_approve_by_non_approver_returns_403(self, authenticated_client, pending_record):
        response = authenticated_client.post(f'/approvals/{pending_record.id}/approve/')
        assert response.status_code == status.HTTP_403_FORBIDDEN


@pytest.mark.django_db
class TestApprovalRecordReject:
    def test_reject_pending_record(self, approver_client, pending_record, approver_user):
        response = approver_client.post(f'/approvals/{pending_record.id}/reject/')
        assert response.status_code == status.HTTP_200_OK
        pending_record.refresh_from_db()
        assert pending_record.status == 'rejected'

    def test_reject_with_comment(self, approver_client, pending_record):
        response = approver_client.post(f'/approvals/{pending_record.id}/reject/', {'comment': '不同意'})
        assert response.status_code == status.HTTP_200_OK

    def test_reject_updates_application_status(self, approver_client, pending_record, approving_application):
        approver_client.post(f'/approvals/{pending_record.id}/reject/')
        approving_application.refresh_from_db()
        assert approving_application.status == 'rejected'

    def test_reject_already_processed_returns_400(self, approver_client, pending_record, approver_user):
        pending_record.approve(approver_user, '同意')
        response = approver_client.post(f'/approvals/{pending_record.id}/reject/')
        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_reject_by_non_approver_returns_403(self, authenticated_client, pending_record):
        response = authenticated_client.post(f'/approvals/{pending_record.id}/reject/')
        assert response.status_code == status.HTTP_403_FORBIDDEN


@pytest.mark.django_db
class TestApprovalRecordReturnToApplicant:
    def test_return_to_applicant_success(self, approver_client, pending_record, approver_user):
        response = approver_client.post(f'/approvals/{pending_record.id}/return_to_applicant/')
        assert response.status_code == status.HTTP_200_OK
        pending_record.refresh_from_db()
        assert pending_record.status == 'returned'

    def test_return_to_applicant_with_comment(self, approver_client, pending_record):
        response = approver_client.post(f'/approvals/{pending_record.id}/return_to_applicant/', {'comment': '请补充材料'})
        assert response.status_code == status.HTTP_200_OK

    def test_return_to_applicant_updates_application(self, approver_client, pending_record, approving_application):
        approver_client.post(f'/approvals/{pending_record.id}/return_to_applicant/')
        approving_application.refresh_from_db()
        assert approving_application.status == 'returned'

    def test_return_to_applicant_non_pending_returns_400(self, approver_client, pending_record, approver_user):
        pending_record.approve(approver_user, '同意')
        response = approver_client.post(f'/approvals/{pending_record.id}/return_to_applicant/')
        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_return_to_applicant_by_non_approver_returns_403(self, authenticated_client, pending_record):
        response = authenticated_client.post(f'/approvals/{pending_record.id}/return_to_applicant/')
        assert response.status_code == status.HTTP_403_FORBIDDEN


@pytest.mark.django_db
class TestApprovalRecordTransfer:
    def test_transfer_success(self, approver_client, pending_record, another_approver):
        response = approver_client.post(f'/approvals/{pending_record.id}/transfer/', {
            'transfer_to': another_approver.id
        })
        assert response.status_code == status.HTTP_200_OK
        pending_record.refresh_from_db()
        assert pending_record.status == 'transferred'

    def test_transfer_with_comment(self, approver_client, pending_record, another_approver):
        response = approver_client.post(f'/approvals/{pending_record.id}/transfer/', {
            'transfer_to': another_approver.id,
            'comment': '请代为审批'
        })
        assert response.status_code == status.HTTP_200_OK

    def test_transfer_missing_transfer_to_returns_400(self, approver_client, pending_record):
        response = approver_client.post(f'/approvals/{pending_record.id}/transfer/', {})
        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_transfer_nonexistent_user_returns_404(self, approver_client, pending_record):
        response = approver_client.post(f'/approvals/{pending_record.id}/transfer/', {
            'transfer_to': 99999
        })
        assert response.status_code == status.HTTP_404_NOT_FOUND

    def test_transfer_by_non_approver_returns_403(self, authenticated_client, pending_record, another_approver):
        response = authenticated_client.post(f'/approvals/{pending_record.id}/transfer/', {
            'transfer_to': another_approver.id
        })
        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_transfer_already_processed_returns_400(self, approver_client, pending_record, approver_user, another_approver):
        pending_record.approve(approver_user, '同意')
        response = approver_client.post(f'/approvals/{pending_record.id}/transfer/', {
            'transfer_to': another_approver.id
        })
        assert response.status_code == status.HTTP_400_BAD_REQUEST


@pytest.mark.django_db
class TestApprovalRecordMyPending:
    def test_my_pending_for_approver(self, approver_client, pending_record):
        response = approver_client.get('/approvals/my_pending/')
        assert response.status_code == status.HTTP_200_OK
        assert len(response.data) >= 1

    def test_my_pending_empty_for_non_approver(self, authenticated_client):
        response = authenticated_client.get('/approvals/my_pending/')
        assert response.status_code == status.HTTP_200_OK
        assert response.data == []


@pytest.mark.django_db
class TestStatisticsPendingApprovals:
    def test_pending_approvals_for_approver(self, approver_client, approving_application):
        response = approver_client.get('/statistics/pending_approvals/')
        assert response.status_code == status.HTTP_200_OK
        assert 'count' in response.data
        assert 'list' in response.data
        assert response.data['count'] >= 1

    def test_pending_approvals_for_admin(self, admin_client, approving_application):
        response = admin_client.get('/statistics/pending_approvals/')
        assert response.status_code == status.HTTP_200_OK
        assert 'count' in response.data
        assert 'list' in response.data

    def test_pending_approvals_for_regular_user(self, authenticated_client):
        response = authenticated_client.get('/statistics/pending_approvals/')
        assert response.status_code == status.HTTP_200_OK
        assert response.data == {'count': 0, 'list': []}

    def test_pending_approvals_list_contains_fields(self, approver_client, approving_application):
        response = approver_client.get('/statistics/pending_approvals/')
        assert response.status_code == status.HTTP_200_OK
        if response.data['count'] > 0:
            item = response.data['list'][0]
            assert 'id' in item
            assert 'applicant' in item
            assert 'seal_name' in item
            assert 'seal_number' in item
            assert 'current_node' in item


@pytest.mark.django_db
class TestStatisticsTimeoutProcesses:
    def test_timeout_processes_for_admin(self, admin_client):
        response = admin_client.get('/statistics/timeout_processes/')
        assert response.status_code == status.HTTP_200_OK
        assert 'count' in response.data
        assert 'list' in response.data

    def test_timeout_processes_for_non_admin_returns_403(self, authenticated_client):
        response = authenticated_client.get('/statistics/timeout_processes/')
        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_timeout_processes_for_approver_returns_403(self, approver_client):
        response = approver_client.get('/statistics/timeout_processes/')
        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_timeout_processes_with_timed_out_record(self, admin_client, approving_application, pending_record):
        pending_record.created_at = timezone.now() - timezone.timedelta(hours=25)
        pending_record.save()
        response = admin_client.get('/statistics/timeout_processes/')
        assert response.status_code == status.HTTP_200_OK
        assert response.data['count'] >= 1
        item = response.data['list'][0]
        assert 'application_id' in item
        assert 'seal_name' in item
        assert 'applicant' in item
        assert 'node_name' in item
        assert 'timeout_hours' in item


@pytest.mark.django_db
class TestStatisticsSealUsageFrequency:
    def test_seal_usage_frequency(self, admin_client):
        response = admin_client.get('/statistics/seal_usage_frequency/')
        assert response.status_code == status.HTTP_200_OK
        assert 'count' in response.data
        assert 'list' in response.data

    def test_seal_usage_frequency_with_date_params(self, admin_client):
        start = str(date.today() - timedelta(days=30))
        end = str(date.today() + timedelta(days=1))
        response = admin_client.get(f'/statistics/seal_usage_frequency/?start_date={start}&end_date={end}')
        assert response.status_code == status.HTTP_200_OK

    def test_seal_usage_frequency_with_completed_application(self, admin_client, seal, borrow_reason, department, user, approval_template, approval_node):
        SealApplication.objects.create(
            applicant=user,
            department=department,
            seal=seal,
            borrow_reason=borrow_reason,
            reason_detail='已完成',
            expected_borrow_date=date.today() - timedelta(days=7),
            expected_return_date=date.today(),
            approval_template=approval_template,
            current_node=approval_node,
            status='completed',
            actual_borrow_date=date.today() - timedelta(days=7),
            actual_return_date=date.today(),
            submitted_at=timezone.now() - timedelta(days=8)
        )
        response = admin_client.get('/statistics/seal_usage_frequency/')
        assert response.status_code == status.HTTP_200_OK
        assert response.data['count'] >= 1
        found = any(item['seal__id'] == seal.id for item in response.data['list'])
        assert found

    def test_seal_usage_frequency_excludes_non_completed(self, admin_client, draft_application):
        response = admin_client.get('/statistics/seal_usage_frequency/')
        assert response.status_code == status.HTTP_200_OK
        for item in response.data['list']:
            assert item['usage_count'] > 0

    def test_seal_usage_frequency_start_date_filter(self, admin_client, seal, borrow_reason, department, user, approval_template, approval_node):
        SealApplication.objects.create(
            applicant=user,
            department=department,
            seal=seal,
            borrow_reason=borrow_reason,
            reason_detail='已完成',
            expected_borrow_date=date.today() - timedelta(days=7),
            expected_return_date=date.today(),
            approval_template=approval_template,
            current_node=approval_node,
            status='completed',
            actual_borrow_date=date.today() - timedelta(days=7),
            actual_return_date=date.today(),
            submitted_at=timezone.now() - timedelta(days=8)
        )
        future_start = str(date.today() + timedelta(days=1))
        response = admin_client.get(f'/statistics/seal_usage_frequency/?start_date={future_start}')
        assert response.status_code == status.HTTP_200_OK
        assert response.data['count'] == 0


@pytest.mark.django_db
class TestSealApplicationApproverCanApprove:
    def test_approve_moves_to_next_node_or_borrowed(self, approver_client, pending_record, approving_application, approval_node, second_approval_node):
        response = approver_client.post(f'/approvals/{pending_record.id}/approve/')
        assert response.status_code == status.HTTP_200_OK
        approving_application.refresh_from_db()
        assert approving_application.status in ['approving', 'borrowed']


@pytest.mark.django_db
class TestSealApplicationCompleteReturnUpdatesSeal:
    def test_complete_return_sets_seal_active(self, admin_client, returning_application, seal):
        response = admin_client.post(f'/applications/{returning_application.id}/complete_return/')
        assert response.status_code == status.HTTP_200_OK
        seal.refresh_from_db()
        assert seal.status == 'active'
