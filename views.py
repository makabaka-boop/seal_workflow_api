from django.utils import timezone
from rest_framework import viewsets, permissions, status
from rest_framework.decorators import action
from rest_framework.response import Response
from django_filters.rest_framework import DjangoFilterBackend
from django.db.models import Count, Q
from django.contrib.auth import get_user_model
from .models import SealApplication, ApprovalRecord
from .serializers import (
    SealApplicationSerializer,
    SealApplicationDetailSerializer,
    SealApplicationCreateSerializer,
    ApprovalRecordSerializer,
    ApprovalActionCreateSerializer
)
from .filters import SealApplicationFilter
from users.permissions import IsOwnerOrAdmin, IsApprover
from audit.models import AuditLog

User = get_user_model()


class SealApplicationViewSet(viewsets.ModelViewSet):
    queryset = SealApplication.objects.filter(is_deleted=False)
    serializer_class = SealApplicationSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend]
    filterset_class = SealApplicationFilter

    def get_serializer_class(self):
        if self.action == 'retrieve':
            return SealApplicationDetailSerializer
        elif self.action == 'create':
            return SealApplicationCreateSerializer
        return SealApplicationSerializer

    def get_queryset(self):
        user = self.request.user
        queryset = SealApplication.objects.filter(is_deleted=False)
        
        if user.is_admin:
            return queryset
        elif user.is_approver:
            from workflow.models import ApprovalNode
            user_nodes = ApprovalNode.objects.filter(
                Q(approvers=user) | Q(departments__users=user),
                is_deleted=False
            ).distinct()
            return queryset.filter(
                Q(applicant=user) | 
                Q(current_node__in=user_nodes, status='approving')
            ).distinct()
        else:
            return queryset.filter(applicant=user)

    def perform_create(self, serializer):
        application = serializer.save(
            applicant=self.request.user,
            department=self.request.user.department
        )
        AuditLog.log(
            user=self.request.user,
            model_name='SealApplication',
            object_id=application.id,
            action='create',
            description=f'创建借用申请: {application.seal.name}'
        )

    def perform_destroy(self, instance):
        AuditLog.log(
            user=self.request.user,
            model_name='SealApplication',
            object_id=instance.id,
            action='soft_delete',
            description=f'删除借用申请: {instance.seal.name}'
        )
        instance.delete()

    @action(detail=True, methods=['post'])
    def submit(self, request, pk=None):
        application = self.get_object()
        try:
            application.submit()
            AuditLog.log(
                user=request.user,
                model_name='SealApplication',
                object_id=application.id,
                action='submit',
                description=f'提交借用申请: {application.seal.name}'
            )
            return Response({'message': '申请已提交'})
        except ValueError as e:
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=True, methods=['post'])
    def cancel(self, request, pk=None):
        application = self.get_object()
        try:
            application.cancel()
            AuditLog.log(
                user=request.user,
                model_name='SealApplication',
                object_id=application.id,
                action='cancel',
                description=f'取消借用申请: {application.seal.name}'
            )
            return Response({'message': '申请已取消'})
        except ValueError as e:
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=True, methods=['post'])
    def return_seal(self, request, pk=None):
        application = self.get_object()
        try:
            application.return_seal()
            AuditLog.log(
                user=request.user,
                model_name='SealApplication',
                object_id=application.id,
                action='return_seal',
                description=f'申请归还印章: {application.seal.name}'
            )
            return Response({'message': '已申请归还印章'})
        except ValueError as e:
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=True, methods=['post'])
    def complete_return(self, request, pk=None):
        application = self.get_object()
        if not request.user.is_admin:
            return Response({'error': '只有管理员可以完成归还'}, status=status.HTTP_403_FORBIDDEN)
        try:
            application.complete_return()
            AuditLog.log(
                user=request.user,
                model_name='SealApplication',
                object_id=application.id,
                action='return_seal',
                description=f'完成印章归还: {application.seal.name}'
            )
            return Response({'message': '印章已归还'})
        except ValueError as e:
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=False, methods=['get'])
    def my_applications(self, request):
        applications = self.get_queryset().filter(applicant=request.user)
        page = self.paginate_queryset(applications)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)
        serializer = self.get_serializer(applications, many=True)
        return Response(serializer.data)

    @action(detail=False, methods=['get'])
    def pending_approvals(self, request):
        if not request.user.is_approver and not request.user.is_admin:
            return Response([])
        
        user = request.user
        from workflow.models import ApprovalNode
        approval_nodes = ApprovalNode.objects.filter(
            Q(approvers=user) | Q(departments__users=user),
            is_deleted=False
        ).distinct()
        applications = self.get_queryset().filter(
            current_node__in=approval_nodes,
            status='approving'
        ).distinct()
        
        page = self.paginate_queryset(applications)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)
        serializer = self.get_serializer(applications, many=True)
        return Response(serializer.data)

    @action(detail=False, methods=['get'])
    def statistics(self, request):
        total = self.get_queryset().count()
        draft = self.get_queryset().filter(status='draft').count()
        approving = self.get_queryset().filter(status='approving').count()
        borrowed = self.get_queryset().filter(status='borrowed').count()
        returning = self.get_queryset().filter(status='returning').count()
        completed = self.get_queryset().filter(status='completed').count()
        rejected = self.get_queryset().filter(status='rejected').count()
        returned = self.get_queryset().filter(status='returned').count()
        cancelled = self.get_queryset().filter(status='cancelled').count()
        closed = self.get_queryset().filter(status='closed').count()
        
        return Response({
            'total': total,
            'draft': draft,
            'approving': approving,
            'borrowed': borrowed,
            'returning': returning,
            'completed': completed,
            'rejected': rejected,
            'returned': returned,
            'cancelled': cancelled,
            'closed': closed
        })


class ApprovalRecordViewSet(viewsets.ModelViewSet):
    queryset = ApprovalRecord.objects.all()
    serializer_class = ApprovalRecordSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['application', 'node', 'status']

    def get_permissions(self):
        if self.action in ['approve', 'reject', 'return_to_applicant', 'transfer']:
            return [IsApprover()]
        return super().get_permissions()

    @action(detail=True, methods=['post'])
    def approve(self, request, pk=None):
        record = self.get_object()
        try:
            record.approve(request.user, request.data.get('comment', ''))
            AuditLog.log(
                user=request.user,
                model_name='ApprovalRecord',
                object_id=record.id,
                action='approve',
                description=f'审批通过: {record.application.seal.name}'
            )
            return Response({'message': '审批通过'})
        except ValueError as e:
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=True, methods=['post'])
    def reject(self, request, pk=None):
        record = self.get_object()
        try:
            record.reject(request.user, request.data.get('comment', ''))
            AuditLog.log(
                user=request.user,
                model_name='ApprovalRecord',
                object_id=record.id,
                action='reject',
                description=f'审批驳回: {record.application.seal.name}'
            )
            return Response({'message': '已驳回'})
        except ValueError as e:
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=True, methods=['post'])
    def return_to_applicant(self, request, pk=None):
        record = self.get_object()
        try:
            record.return_to_applicant(request.user, request.data.get('comment', ''))
            AuditLog.log(
                user=request.user,
                model_name='ApprovalRecord',
                object_id=record.id,
                action='return',
                description=f'退回申请人: {record.application.seal.name}'
            )
            return Response({'message': '已退回申请人'})
        except ValueError as e:
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=True, methods=['post'])
    def transfer(self, request, pk=None):
        record = self.get_object()
        transfer_to_id = request.data.get('transfer_to')
        if not transfer_to_id:
            return Response({'error': 'transfer_to为必填项'}, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            transfer_to = User.objects.get(id=transfer_to_id)
        except User.DoesNotExist:
            return Response({'error': '转交给的用户不存在'}, status=status.HTTP_404_NOT_FOUND)
        
        try:
            record.transfer(request.user, transfer_to, request.data.get('comment', ''))
            AuditLog.log(
                user=request.user,
                model_name='ApprovalRecord',
                object_id=record.id,
                action='transfer',
                description=f'转交给{transfer_to.username}: {record.application.seal.name}'
            )
            return Response({'message': '已转交'})
        except ValueError as e:
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=False, methods=['get'])
    def my_pending(self, request):
        if not request.user.is_approver:
            return Response([])
        
        user = request.user
        from workflow.models import ApprovalNode
        approval_nodes = ApprovalNode.objects.filter(
            Q(approvers=user) | Q(departments__users=user),
            is_deleted=False
        ).distinct()
        
        records = ApprovalRecord.objects.filter(
            status='pending',
            node__in=approval_nodes
        ).distinct()
        
        serializer = self.get_serializer(records, many=True)
        return Response(serializer.data)


class StatisticsViewSet(viewsets.ViewSet):
    permission_classes = [permissions.IsAuthenticated]

    @action(detail=False, methods=['get'])
    def pending_approvals(self, request):
        user = request.user
        if not user.is_approver and not user.is_admin:
            return Response({'count': 0, 'list': []})
        
        from workflow.models import ApprovalNode
        approval_nodes = ApprovalNode.objects.filter(
            Q(approvers=user) | Q(departments__users=user),
            is_deleted=False
        ).distinct()
        
        applications = SealApplication.objects.filter(
            is_deleted=False,
            current_node__in=approval_nodes,
            status='approving'
        ).select_related('applicant', 'seal', 'current_node')
        
        data = []
        for app in applications:
            data.append({
                'id': app.id,
                'applicant': app.applicant.username,
                'seal_name': app.seal.name,
                'seal_number': app.seal.number,
                'current_node': app.current_node.name,
                'submitted_at': app.submitted_at,
                'created_at': app.created_at
            })
        
        return Response({
            'count': len(data),
            'list': data
        })

    @action(detail=False, methods=['get'])
    def timeout_processes(self, request):
        if not request.user.is_admin:
            return Response({'error': '只有管理员可以查看'}, status=status.HTTP_403_FORBIDDEN)
        
        from django.db.models import F, ExpressionWrapper, DateTimeField
        now = timezone.now()
        
        pending_records = ApprovalRecord.objects.filter(
            status='pending',
            node__timeout_hours__gt=0
        ).select_related('application', 'node')
        
        timeout_list = []
        for record in pending_records:
            timeout_time = record.created_at + timezone.timedelta(hours=record.node.timeout_hours)
            if now >= timeout_time:
                timeout_hours = (now - timeout_time).total_seconds() / 3600
                timeout_list.append({
                    'application_id': record.application.id,
                    'seal_name': record.application.seal.name,
                    'applicant': record.application.applicant.username,
                    'node_name': record.node.name,
                    'created_at': record.created_at,
                    'timeout_time': timeout_time,
                    'timeout_hours': round(timeout_hours, 2)
                })
        
        timeout_list.sort(key=lambda x: x['timeout_hours'], reverse=True)
        
        return Response({
            'count': len(timeout_list),
            'list': timeout_list
        })

    @action(detail=False, methods=['get'])
    def seal_usage_frequency(self, request):
        start_date = request.query_params.get('start_date')
        end_date = request.query_params.get('end_date')
        
        queryset = SealApplication.objects.filter(is_deleted=False, status='completed')
        
        if start_date:
            queryset = queryset.filter(created_at__date__gte=start_date)
        if end_date:
            queryset = queryset.filter(created_at__date__lte=end_date)
        
        usage_stats = queryset.values(
            'seal__id',
            'seal__name',
            'seal__number'
        ).annotate(
            usage_count=Count('id')
        ).order_by('-usage_count')
        
        return Response({
            'count': len(usage_stats),
            'list': list(usage_stats)
        })
