from unittest.mock import patch, MagicMock
from django.test import TestCase, RequestFactory
from django.utils import timezone
from datetime import date, timedelta
from rest_framework.test import APIRequestFactory, force_authenticate
from rest_framework import status

from .base import BaseTestCase


class SealApplicationViewSetTest(BaseTestCase):
    def setUp(self):
        super().setUp()
        self.factory = APIRequestFactory()
        
        self.patcher = patch.multiple(
            'applications.views',
            SealApplication=MagicMock(),
            ApprovalRecord=MagicMock(),
            AuditLog=MagicMock(),
            IsOwnerOrAdmin=MagicMock(),
            IsApprover=MagicMock(),
            DjangoFilterBackend=MagicMock(),
        )
        self.patcher.start()
        self.addCleanup(self.patcher.stop)

    def _get_view(self, action='list'):
        from applications.views import SealApplicationViewSet
        view = SealApplicationViewSet.as_view({'get': 'list', 'post': 'create'})
        if action == 'retrieve':
            view = SealApplicationViewSet.as_view({'get': 'retrieve'})
        elif action == 'destroy':
            view = SealApplicationViewSet.as_view({'delete': 'destroy'})
        elif action == 'submit':
            view = SealApplicationViewSet.as_view({'post': 'submit'})
        elif action == 'cancel':
            view = SealApplicationViewSet.as_view({'post': 'cancel'})
        elif action == 'return_seal':
            view = SealApplicationViewSet.as_view({'post': 'return_seal'})
        elif action == 'complete_return':
            view = SealApplicationViewSet.as_view({'post': 'complete_return'})
        elif action == 'my_applications':
            view = SealApplicationViewSet.as_view({'get': 'my_applications'})
        elif action == 'pending_approvals':
            view = SealApplicationViewSet.as_view({'get': 'pending_approvals'})
        elif action == 'statistics':
            view = SealApplicationViewSet.as_view({'get': 'statistics'})
        return view

    def _create_mock_application(self, id=1, status='draft'):
        app = MagicMock()
        app.id = id
        app.seal = self.seal
        app.seal.name = self.seal.name
        app.status = status
        app.applicant = self.applicant
        app.is_deleted = False
        return app

    def test_list_applications_as_admin(self):
        from applications.models import SealApplication
        
        mock_apps = [self._create_mock_application(1), self._create_mock_application(2)]
        mock_qs = MagicMock()
        mock_qs.filter.return_value = mock_qs
        mock_qs.__iter__ = lambda self: iter(mock_apps)
        mock_qs.count.return_value = len(mock_apps)
        
        SealApplication.objects.filter.return_value = mock_qs
        
        view = self._get_view('list')
        request = self.factory.get('/api/applications/')
        request.user = self.admin_user
        
        with patch('applications.views.SealApplicationSerializer') as mock_serializer:
            mock_serializer.return_value.data = [{'id': 1}, {'id': 2}]
            response = view(request)
            
            self.assertEqual(response.status_code, status.HTTP_200_OK)
            SealApplication.objects.filter.assert_called_with(is_deleted=False)

    def test_list_applications_as_regular_user(self):
        from applications.models import SealApplication
        
        mock_app = self._create_mock_application(1)
        mock_qs = MagicMock()
        mock_qs.filter.return_value = mock_qs
        mock_qs.__iter__ = lambda self: iter([mock_app])
        mock_qs.count.return_value = 1
        
        SealApplication.objects.filter.return_value = mock_qs
        mock_qs.filter.return_value = mock_qs
        
        view = self._get_view('list')
        request = self.factory.get('/api/applications/')
        request.user = self.regular_user
        
        with patch('applications.views.SealApplicationSerializer') as mock_serializer:
            mock_serializer.return_value.data = [{'id': 1}]
            response = view(request)
            
            self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_create_application(self):
        from applications.models import SealApplication
        
        mock_app = self._create_mock_application(1)
        
        view = self._get_view('create')
        data = {
            'seal': 1,
            'borrow_reason': 1,
            'reason_detail': '测试借用',
            'expected_borrow_date': self.tomorrow.isoformat(),
            'expected_return_date': self.next_week.isoformat()
        }
        request = self.factory.post('/api/applications/', data, format='json')
        request.user = self.applicant
        
        with patch('applications.views.SealApplicationCreateSerializer') as mock_serializer_class:
            mock_serializer = MagicMock()
            mock_serializer.is_valid.return_value = True
            mock_serializer.save.return_value = mock_app
            mock_serializer_class.return_value = mock_serializer
            
            with patch('applications.views.AuditLog') as mock_audit_log:
                response = view(request)
                
                self.assertEqual(response.status_code, status.HTTP_201_CREATED)
                mock_serializer.save.assert_called_once()
                mock_audit_log.log.assert_called_once()

    def test_submit_application_success(self):
        from applications.models import SealApplication
        
        mock_app = self._create_mock_application(1, status='draft')
        mock_app.submit = MagicMock()
        
        SealApplication.objects.filter.return_value.get.return_value = mock_app
        
        view = self._get_view('submit')
        request = self.factory.post('/api/applications/1/submit/')
        request.user = self.applicant
        
        with patch('applications.views.AuditLog') as mock_audit_log:
            response = view(request, pk=1)
            
            self.assertEqual(response.status_code, status.HTTP_200_OK)
            mock_app.submit.assert_called_once()
            mock_audit_log.log.assert_called_once()

    def test_submit_application_fails(self):
        from applications.models import SealApplication
        
        mock_app = self._create_mock_application(1, status='draft')
        mock_app.submit = MagicMock(side_effect=ValueError('只有草稿状态的申请可以提交'))
        
        SealApplication.objects.filter.return_value.get.return_value = mock_app
        
        view = self._get_view('submit')
        request = self.factory.post('/api/applications/1/submit/')
        request.user = self.applicant
        
        response = view(request, pk=1)
        
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('error', response.data)

    def test_cancel_application_success(self):
        from applications.models import SealApplication
        
        mock_app = self._create_mock_application(1, status='draft')
        mock_app.cancel = MagicMock()
        
        SealApplication.objects.filter.return_value.get.return_value = mock_app
        
        view = self._get_view('cancel')
        request = self.factory.post('/api/applications/1/cancel/')
        request.user = self.applicant
        
        with patch('applications.views.AuditLog') as mock_audit_log:
            response = view(request, pk=1)
            
            self.assertEqual(response.status_code, status.HTTP_200_OK)
            mock_app.cancel.assert_called_once()
            mock_audit_log.log.assert_called_once()

    def test_return_seal_success(self):
        from applications.models import SealApplication
        
        mock_app = self._create_mock_application(1, status='borrowed')
        mock_app.return_seal = MagicMock()
        
        SealApplication.objects.filter.return_value.get.return_value = mock_app
        
        view = self._get_view('return_seal')
        request = self.factory.post('/api/applications/1/return_seal/')
        request.user = self.applicant
        
        with patch('applications.views.AuditLog') as mock_audit_log:
            response = view(request, pk=1)
            
            self.assertEqual(response.status_code, status.HTTP_200_OK)
            mock_app.return_seal.assert_called_once()
            mock_audit_log.log.assert_called_once()

    def test_complete_return_as_admin_success(self):
        from applications.models import SealApplication
        
        mock_app = self._create_mock_application(1, status='returning')
        mock_app.complete_return = MagicMock()
        
        SealApplication.objects.filter.return_value.get.return_value = mock_app
        
        view = self._get_view('complete_return')
        request = self.factory.post('/api/applications/1/complete_return/')
        request.user = self.admin_user
        
        with patch('applications.views.AuditLog') as mock_audit_log:
            response = view(request, pk=1)
            
            self.assertEqual(response.status_code, status.HTTP_200_OK)
            mock_app.complete_return.assert_called_once()

    def test_complete_return_as_non_admin_forbidden(self):
        from applications.models import SealApplication
        
        mock_app = self._create_mock_application(1, status='returning')
        
        SealApplication.objects.filter.return_value.get.return_value = mock_app
        
        view = self._get_view('complete_return')
        request = self.factory.post('/api/applications/1/complete_return/')
        request.user = self.regular_user
        
        response = view(request, pk=1)
        
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_my_applications(self):
        from applications.models import SealApplication
        
        mock_apps = [self._create_mock_application(1)]
        mock_qs = MagicMock()
        mock_qs.filter.return_value = mock_qs
        mock_qs.__iter__ = lambda self: iter(mock_apps)
        mock_qs.count.return_value = len(mock_apps)
        
        SealApplication.objects.filter.return_value = mock_qs
        mock_qs.filter.return_value = mock_qs
        
        view = self._get_view('my_applications')
        request = self.factory.get('/api/applications/my_applications/')
        request.user = self.applicant
        
        with patch('applications.views.SealApplicationSerializer') as mock_serializer:
            mock_serializer.return_value.data = [{'id': 1}]
            response = view(request)
            
            self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_pending_approvals_as_approver(self):
        from applications.models import SealApplication
        
        mock_apps = [self._create_mock_application(1, status='approving')]
        mock_qs = MagicMock()
        mock_qs.filter.return_value = mock_qs
        mock_qs.distinct.return_value = mock_qs
        mock_qs.__iter__ = lambda self: iter(mock_apps)
        mock_qs.count.return_value = len(mock_apps)
        
        SealApplication.objects.filter.return_value = mock_qs
        mock_qs.filter.return_value = mock_qs
        mock_qs.distinct.return_value = mock_qs
        
        view = self._get_view('pending_approvals')
        request = self.factory.get('/api/applications/pending_approvals/')
        request.user = self.approver1
        
        with patch('workflow.models.ApprovalNode') as mock_node_model:
            mock_node_model.objects.filter.return_value.distinct.return_value = [self.approval_node1]
            
            with patch('applications.views.SealApplicationSerializer') as mock_serializer:
                mock_serializer.return_value.data = [{'id': 1}]
                response = view(request)
                
                self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_pending_approvals_as_non_approver_empty(self):
        view = self._get_view('pending_approvals')
        request = self.factory.get('/api/applications/pending_approvals/')
        request.user = self.regular_user
        
        response = view(request)
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data, [])

    def test_statistics(self):
        from applications.models import SealApplication
        
        mock_qs = MagicMock()
        mock_qs.filter.return_value.count.return_value = 0
        mock_qs.count.return_value = 10
        
        SealApplication.objects.filter.return_value = mock_qs
        
        view = self._get_view('statistics')
        request = self.factory.get('/api/applications/statistics/')
        request.user = self.admin_user
        
        response = view(request)
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('total', response.data)
        self.assertIn('draft', response.data)
        self.assertIn('approving', response.data)
        self.assertIn('borrowed', response.data)
        self.assertIn('completed', response.data)

    def test_soft_delete(self):
        from applications.models import SealApplication
        
        mock_app = self._create_mock_application(1, status='draft')
        mock_app.delete = MagicMock()
        
        SealApplication.objects.filter.return_value.get.return_value = mock_app
        
        view = self._get_view('destroy')
        request = self.factory.delete('/api/applications/1/')
        request.user = self.applicant
        
        with patch('applications.views.AuditLog') as mock_audit_log:
            response = view(request, pk=1)
            
            self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
            mock_app.delete.assert_called_once()
            mock_audit_log.log.assert_called_once()


class ApprovalRecordViewSetTest(BaseTestCase):
    def setUp(self):
        super().setUp()
        self.factory = APIRequestFactory()
        
        self.patcher = patch.multiple(
            'applications.views',
            ApprovalRecord=MagicMock(),
            SealApplication=MagicMock(),
            AuditLog=MagicMock(),
            User=MagicMock(),
        )
        self.patcher.start()
        self.addCleanup(self.patcher.stop)

    def _get_view(self, action='list'):
        from applications.views import ApprovalRecordViewSet
        view_map = {
            'list': {'get': 'list'},
            'approve': {'post': 'approve'},
            'reject': {'post': 'reject'},
            'return_to_applicant': {'post': 'return_to_applicant'},
            'transfer': {'post': 'transfer'},
            'my_pending': {'get': 'my_pending'},
        }
        return ApprovalRecordViewSet.as_view(view_map.get(action, {'get': 'list'}))

    def _create_mock_approval_record(self, id=1, status='pending'):
        record = MagicMock()
        record.id = id
        record.status = status
        record.application = MagicMock()
        record.application.seal = self.seal
        record.application.seal.name = self.seal.name
        record.node = self.approval_node1
        return record

    def test_approve_success(self):
        from applications.models import ApprovalRecord
        
        mock_record = self._create_mock_approval_record(1, 'pending')
        mock_record.approve = MagicMock()
        
        ApprovalRecord.objects.get.return_value = mock_record
        
        view = self._get_view('approve')
        data = {'comment': '同意申请'}
        request = self.factory.post('/api/approvals/1/approve/', data, format='json')
        request.user = self.approver1
        
        with patch('applications.views.AuditLog') as mock_audit_log:
            response = view(request, pk=1)
            
            self.assertEqual(response.status_code, status.HTTP_200_OK)
            mock_record.approve.assert_called_once_with(self.approver1, '同意申请')
            mock_audit_log.log.assert_called_once()

    def test_approve_fails(self):
        from applications.models import ApprovalRecord
        
        mock_record = self._create_mock_approval_record(1, 'pending')
        mock_record.approve = MagicMock(side_effect=ValueError('您没有权限审批此节点'))
        
        ApprovalRecord.objects.get.return_value = mock_record
        
        view = self._get_view('approve')
        request = self.factory.post('/api/approvals/1/approve/', format='json')
        request.user = self.approver1
        
        response = view(request, pk=1)
        
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('error', response.data)

    def test_reject_success(self):
        from applications.models import ApprovalRecord
        
        mock_record = self._create_mock_approval_record(1, 'pending')
        mock_record.reject = MagicMock()
        
        ApprovalRecord.objects.get.return_value = mock_record
        
        view = self._get_view('reject')
        data = {'comment': '资料不全'}
        request = self.factory.post('/api/approvals/1/reject/', data, format='json')
        request.user = self.approver1
        
        with patch('applications.views.AuditLog') as mock_audit_log:
            response = view(request, pk=1)
            
            self.assertEqual(response.status_code, status.HTTP_200_OK)
            mock_record.reject.assert_called_once_with(self.approver1, '资料不全')
            mock_audit_log.log.assert_called_once()

    def test_return_to_applicant_success(self):
        from applications.models import ApprovalRecord
        
        mock_record = self._create_mock_approval_record(1, 'pending')
        mock_record.return_to_applicant = MagicMock()
        
        ApprovalRecord.objects.get.return_value = mock_record
        
        view = self._get_view('return_to_applicant')
        data = {'comment': '请补充材料'}
        request = self.factory.post('/api/approvals/1/return_to_applicant/', data, format='json')
        request.user = self.approver1
        
        with patch('applications.views.AuditLog') as mock_audit_log:
            response = view(request, pk=1)
            
            self.assertEqual(response.status_code, status.HTTP_200_OK)
            mock_record.return_to_applicant.assert_called_once_with(self.approver1, '请补充材料')
            mock_audit_log.log.assert_called_once()

    def test_transfer_success(self):
        from applications.models import ApprovalRecord, User
        
        mock_record = self._create_mock_approval_record(1, 'pending')
        mock_record.transfer = MagicMock()
        
        ApprovalRecord.objects.get.return_value = mock_record
        User.objects.get.return_value = self.approver2
        
        view = self._get_view('transfer')
        data = {'transfer_to': 2, 'comment': '请你审批'}
        request = self.factory.post('/api/approvals/1/transfer/', data, format='json')
        request.user = self.approver1
        
        with patch('applications.views.AuditLog') as mock_audit_log:
            response = view(request, pk=1)
            
            self.assertEqual(response.status_code, status.HTTP_200_OK)
            mock_record.transfer.assert_called_once_with(self.approver1, self.approver2, '请你审批')
            mock_audit_log.log.assert_called_once()

    def test_transfer_missing_transfer_to(self):
        view = self._get_view('transfer')
        data = {'comment': '请你审批'}
        request = self.factory.post('/api/approvals/1/transfer/', data, format='json')
        request.user = self.approver1
        
        response = view(request, pk=1)
        
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('error', response.data)

    def test_transfer_user_not_found(self):
        from applications.models import User
        
        User.DoesNotExist = Exception
        User.objects.get.side_effect = User.DoesNotExist
        
        view = self._get_view('transfer')
        data = {'transfer_to': 999, 'comment': '请你审批'}
        request = self.factory.post('/api/approvals/1/transfer/', data, format='json')
        request.user = self.approver1
        
        response = view(request, pk=1)
        
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertIn('error', response.data)

    def test_my_pending_as_approver(self):
        from applications.models import ApprovalRecord
        
        mock_records = [self._create_mock_approval_record(1)]
        mock_qs = MagicMock()
        mock_qs.filter.return_value.distinct.return_value = mock_qs
        mock_qs.__iter__ = lambda self: iter(mock_records)
        
        ApprovalRecord.objects.filter.return_value.distinct.return_value = mock_qs
        
        view = self._get_view('my_pending')
        request = self.factory.get('/api/approvals/my_pending/')
        request.user = self.approver1
        
        with patch('workflow.models.ApprovalNode') as mock_node_model:
            mock_node_model.objects.filter.return_value.distinct.return_value = [self.approval_node1]
            
            with patch('applications.views.ApprovalRecordSerializer') as mock_serializer:
                mock_serializer.return_value.data = [{'id': 1}]
                response = view(request)
                
                self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_my_pending_as_non_approver_empty(self):
        view = self._get_view('my_pending')
        request = self.factory.get('/api/approvals/my_pending/')
        request.user = self.regular_user
        
        response = view(request)
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data, [])


class StatisticsViewSetTest(BaseTestCase):
    def setUp(self):
        super().setUp()
        self.factory = APIRequestFactory()
        
        self.patcher = patch.multiple(
            'applications.views',
            SealApplication=MagicMock(),
            ApprovalRecord=MagicMock(),
        )
        self.patcher.start()
        self.addCleanup(self.patcher.stop)

    def _get_view(self, action):
        from applications.views import StatisticsViewSet
        return StatisticsViewSet.as_view({'get': action})

    def test_pending_approvals_as_admin(self):
        from applications.models import SealApplication
        
        mock_apps = [MagicMock()]
        mock_qs = MagicMock()
        mock_qs.filter.return_value.select_related.return_value = mock_apps
        mock_qs.__iter__ = lambda self: iter(mock_apps)
        
        SealApplication.objects.filter.return_value.select_related.return_value = mock_apps
        
        view = self._get_view('pending_approvals')
        request = self.factory.get('/api/statistics/pending_approvals/')
        request.user = self.admin_user
        
        with patch('workflow.models.ApprovalNode') as mock_node_model:
            mock_node_model.objects.filter.return_value.distinct.return_value = [self.approval_node1]
            
            response = view(request)
            
            self.assertEqual(response.status_code, status.HTTP_200_OK)
            self.assertIn('count', response.data)
            self.assertIn('list', response.data)

    def test_pending_approvals_as_non_approver_zero(self):
        view = self._get_view('pending_approvals')
        request = self.factory.get('/api/statistics/pending_approvals/')
        request.user = self.regular_user
        
        response = view(request)
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 0)
        self.assertEqual(response.data['list'], [])

    def test_timeout_processes_as_admin(self):
        from applications.models import ApprovalRecord
        
        mock_records = []
        mock_qs = MagicMock()
        mock_qs.filter.return_value.select_related.return_value = mock_records
        mock_qs.__iter__ = lambda self: iter(mock_records)
        
        ApprovalRecord.objects.filter.return_value.select_related.return_value = mock_qs
        
        view = self._get_view('timeout_processes')
        request = self.factory.get('/api/statistics/timeout_processes/')
        request.user = self.admin_user
        
        response = view(request)
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('count', response.data)
        self.assertIn('list', response.data)

    def test_timeout_processes_as_non_admin_forbidden(self):
        view = self._get_view('timeout_processes')
        request = self.factory.get('/api/statistics/timeout_processes/')
        request.user = self.regular_user
        
        response = view(request)
        
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_seal_usage_frequency(self):
        from applications.models import SealApplication
        
        mock_stats = [
            {'seal__id': 1, 'seal__name': '公章', 'seal__number': 'GZ-001', 'usage_count': 10},
            {'seal__id': 2, 'seal__name': '合同章', 'seal__number': 'HT-001', 'usage_count': 5},
        ]
        mock_qs = MagicMock()
        mock_qs.filter.return_value = mock_qs
        mock_qs.values.return_value.annotate.return_value.order_by.return_value = mock_stats
        mock_qs.__iter__ = lambda self: iter(mock_stats)
        mock_qs.__len__ = lambda self: len(mock_stats)
        
        SealApplication.objects.filter.return_value = mock_qs
        
        view = self._get_view('seal_usage_frequency')
        request = self.factory.get('/api/statistics/seal_usage_frequency/')
        request.user = self.admin_user
        
        response = view(request)
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('count', response.data)
        self.assertIn('list', response.data)
        self.assertEqual(response.data['count'], 2)

    def test_seal_usage_frequency_with_date_range(self):
        from applications.models import SealApplication
        
        mock_stats = []
        mock_qs = MagicMock()
        mock_qs.filter.return_value = mock_qs
        mock_qs.values.return_value.annotate.return_value.order_by.return_value = mock_stats
        mock_qs.__iter__ = lambda self: iter(mock_stats)
        mock_qs.__len__ = lambda self: 0
        
        SealApplication.objects.filter.return_value = mock_qs
        
        view = self._get_view('seal_usage_frequency')
        start_date = self.today - timedelta(days=30)
        end_date = self.today
        params = {
            'start_date': start_date.isoformat(),
            'end_date': end_date.isoformat()
        }
        request = self.factory.get('/api/statistics/seal_usage_frequency/', params)
        request.user = self.admin_user
        
        response = view(request)
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('count', response.data)
