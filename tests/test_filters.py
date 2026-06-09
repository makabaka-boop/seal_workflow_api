"""Unit tests for ``applications.filters.SealApplicationFilter``.

Filters are a thin layer but they decide which applications a user (or a
report) sees. Misconfigured field names or lookup expressions cause silent
correctness bugs, so we exercise each declared filter with normal,
boundary, and out-of-range inputs.
"""

import datetime

import pytest
from django.utils import timezone

from applications.filters import SealApplicationFilter
from applications.models import SealApplication


pytestmark = pytest.mark.django_db


@pytest.fixture
def queryset():
    return SealApplication.objects.filter(is_deleted=False)


@pytest.fixture
def applications_with_dates(db, user, department, seal, borrow_reason):
    """Create applications with a spread of created_at / borrow dates."""
    today = timezone.now().date()

    apps = []
    # 1. Created today, borrow today.
    apps.append(SealApplication.objects.create(
        applicant=user, department=department, seal=seal,
        borrow_reason=borrow_reason, reason_detail='today',
        expected_borrow_date=today,
        expected_return_date=today + datetime.timedelta(days=1),
    ))
    # 2. Created today (auto), borrow tomorrow.
    apps.append(SealApplication.objects.create(
        applicant=user, department=department, seal=seal,
        borrow_reason=borrow_reason, reason_detail='tomorrow',
        expected_borrow_date=today + datetime.timedelta(days=1),
        expected_return_date=today + datetime.timedelta(days=2),
    ))
    # 3. Created today, borrow next week (boundary tester).
    apps.append(SealApplication.objects.create(
        applicant=user, department=department, seal=seal,
        borrow_reason=borrow_reason, reason_detail='next-week',
        expected_borrow_date=today + datetime.timedelta(days=7),
        expected_return_date=today + datetime.timedelta(days=8),
    ))
    return apps


class TestSealApplicationFilterBasicFields:
    def test_filter_by_status(self, queryset, draft_application):
        f = SealApplicationFilter({'status': 'draft'}, queryset=queryset)
        assert f.is_valid()
        assert list(f.qs) == [draft_application]

    def test_filter_by_status_approving(self, queryset, approving_application):
        f = SealApplicationFilter({'status': 'approving'}, queryset=queryset)
        assert f.is_valid()
        assert list(f.qs) == [approving_application]

    def test_filter_by_applicant(self, queryset, draft_application, user):
        f = SealApplicationFilter({'applicant': user.id}, queryset=queryset)
        assert f.is_valid()
        assert draft_application in f.qs

    def test_filter_by_department(self, queryset, draft_application, department):
        f = SealApplicationFilter({'department': department.id}, queryset=queryset)
        assert f.is_valid()
        assert draft_application in f.qs

    def test_filter_by_seal(self, queryset, draft_application, seal):
        f = SealApplicationFilter({'seal': seal.id}, queryset=queryset)
        assert f.is_valid()
        assert draft_application in f.qs

    def test_filter_by_current_node(self, queryset, approving_application, approval_node):
        f = SealApplicationFilter({'current_node': approval_node.id}, queryset=queryset)
        assert f.is_valid()
        assert list(f.qs) == [approving_application]

    def test_filter_unknown_status_rejected(self, queryset, draft_application):
        # ``status`` is rendered as a ChoiceFilter, so unknown values fail
        # validation rather than silently matching everything.
        f = SealApplicationFilter({'status': 'nonexistent'}, queryset=queryset)
        assert not f.is_valid()
        assert 'status' in f.errors


class TestSealApplicationFilterDateRange:
    def test_borrow_start_date_inclusive(self, queryset, applications_with_dates):
        today = timezone.now().date()
        f = SealApplicationFilter(
            {'borrow_start_date': today.isoformat()}, queryset=queryset
        )
        assert f.is_valid()
        assert f.qs.count() == 3

    def test_borrow_start_date_excludes_earlier(self, queryset, applications_with_dates):
        future = timezone.now().date() + datetime.timedelta(days=2)
        f = SealApplicationFilter(
            {'borrow_start_date': future.isoformat()}, queryset=queryset
        )
        assert f.is_valid()
        assert f.qs.count() == 1  # Only the next-week one remains

    def test_borrow_end_date_inclusive(self, queryset, applications_with_dates):
        today = timezone.now().date()
        f = SealApplicationFilter(
            {'borrow_end_date': today.isoformat()}, queryset=queryset
        )
        assert f.is_valid()
        assert f.qs.count() == 1

    def test_borrow_date_range_combined(self, queryset, applications_with_dates):
        today = timezone.now().date()
        f = SealApplicationFilter(
            {
                'borrow_start_date': today.isoformat(),
                'borrow_end_date': (today + datetime.timedelta(days=2)).isoformat(),
            },
            queryset=queryset,
        )
        assert f.is_valid()
        assert f.qs.count() == 2

    def test_created_at_range(self, queryset, applications_with_dates):
        today = timezone.now().date()
        f = SealApplicationFilter(
            {
                'start_date': today.isoformat(),
                'end_date': today.isoformat(),
            },
            queryset=queryset,
        )
        assert f.is_valid()
        assert f.qs.count() == 3

    def test_invalid_date_string(self, queryset, applications_with_dates):
        f = SealApplicationFilter(
            {'borrow_start_date': 'not-a-date'}, queryset=queryset
        )
        assert not f.is_valid()
        assert 'borrow_start_date' in f.errors

    def test_empty_filter_returns_full_queryset(self, queryset, applications_with_dates):
        f = SealApplicationFilter({}, queryset=queryset)
        assert f.is_valid()
        assert f.qs.count() == 3


class TestSealApplicationFilterRespectsBaseQueryset:
    def test_base_queryset_excludes_deleted(self, draft_application):
        draft_application.delete()  # soft delete
        base_qs = SealApplication.objects.filter(is_deleted=False)
        f = SealApplicationFilter({}, queryset=base_qs)
        assert f.is_valid()
        assert draft_application not in list(f.qs)
