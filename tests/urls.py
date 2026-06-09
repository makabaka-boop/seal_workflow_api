from django.urls import path, include
from rest_framework.routers import DefaultRouter

from applications.views import SealApplicationViewSet, ApprovalRecordViewSet, StatisticsViewSet

router = DefaultRouter()
router.register(r'applications', SealApplicationViewSet)
router.register(r'approvals', ApprovalRecordViewSet)
router.register(r'statistics', StatisticsViewSet, basename='statistics')

urlpatterns = [
    path('api/', include(router.urls)),
]
