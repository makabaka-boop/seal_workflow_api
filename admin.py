from django.contrib import admin
from .models import SealApplication, ApprovalRecord, ApprovalAction


class ApprovalRecordInline(admin.TabularInline):
    model = ApprovalRecord
    extra = 0
    readonly_fields = ['created_at']


class ApprovalActionInline(admin.TabularInline):
    model = ApprovalAction
    extra = 0
    readonly_fields = ['created_at']


@admin.register(SealApplication)
class SealApplicationAdmin(admin.ModelAdmin):
    list_display = ['applicant', 'seal', 'status', 'expected_borrow_date', 'expected_return_date', 'created_at']
    list_filter = ['status', 'department', 'seal', 'created_at']
    search_fields = ['applicant__username', 'seal__name']
    date_hierarchy = 'created_at'
    inlines = [ApprovalRecordInline]


@admin.register(ApprovalRecord)
class ApprovalRecordAdmin(admin.ModelAdmin):
    list_display = ['application', 'node', 'status', 'approver', 'approved_at', 'created_at']
    list_filter = ['status', 'node']
    search_fields = ['application__seal__name']
    inlines = [ApprovalActionInline]


@admin.register(ApprovalAction)
class ApprovalActionAdmin(admin.ModelAdmin):
    list_display = ['record', 'approver', 'action', 'created_at']
    list_filter = ['action']
    search_fields = ['approver__username']
