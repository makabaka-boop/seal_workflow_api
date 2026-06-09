import pytest
from datetime import date, datetime, timedelta
from django.contrib.auth import get_user_model

from users.models import Department
from seals.models import Seal, BorrowReason, SealType
from workflow.models import ApprovalTemplate, ApprovalNode
from applications.models import SealApplication
from applications.filters import SealApplicationFilter

User = get_user_model()


def _create_application(**kwargs):
    defaults = {
        'reason_detail': 'test reason',
        'expected_borrow_date': date.today() + timedelta(days=1),
        'expected_return_date': date.today() + timedelta(days=7),
        'status': 'draft',
    }
    defaults.update(kwargs)
    app = SealApplication.objects.create(**defaults)
    return app


@pytest.mark.django_db
class TestSealApplicationFilterByStatus:

    def test_filter_by_status_returns_correct_applications(self, user, department, seal, borrow_reason):
        app_draft = _create_application(
            applicant=user, department=department, seal=seal,
            borrow_reason=borrow_reason, status='draft'
        )
        app_approving = _create_application(
            applicant=user, department=department, seal=seal,
            borrow_reason=borrow_reason, status='approving'
        )
        app_completed = _create_application(
            applicant=user, department=department, seal=seal,
            borrow_reason=borrow_reason, status='completed'
        )
        qs = SealApplicationFilter({'status': 'draft'}, queryset=SealApplication.objects.all()).qs
        assert app_draft in qs
        assert app_approving not in qs
        assert app_completed not in qs

    def test_filter_by_status_approving(self, user, department, seal, borrow_reason):
        app_draft = _create_application(
            applicant=user, department=department, seal=seal,
            borrow_reason=borrow_reason, status='draft'
        )
        app_approving = _create_application(
            applicant=user, department=department, seal=seal,
            borrow_reason=borrow_reason, status='approving'
        )
        qs = SealApplicationFilter({'status': 'approving'}, queryset=SealApplication.objects.all()).qs
        assert app_approving in qs
        assert app_draft not in qs


@pytest.mark.django_db
class TestSealApplicationFilterByDepartment:

    def test_filter_by_department_returns_correct_applications(self, user, department, seal, borrow_reason):
        other_dept = Department.objects.create(name='其他部门')
        app_in_dept = _create_application(
            applicant=user, department=department, seal=seal,
            borrow_reason=borrow_reason
        )
        app_other_dept = _create_application(
            applicant=user, department=other_dept, seal=seal,
            borrow_reason=borrow_reason
        )
        qs = SealApplicationFilter({'department': department.pk}, queryset=SealApplication.objects.all()).qs
        assert app_in_dept in qs
        assert app_other_dept not in qs

    def test_filter_by_department_with_null_department(self, user, seal, borrow_reason):
        app_no_dept = _create_application(
            applicant=user, department=None, seal=seal,
            borrow_reason=borrow_reason
        )
        qs = SealApplicationFilter({'department': ''}, queryset=SealApplication.objects.all()).qs
        assert app_no_dept in qs


@pytest.mark.django_db
class TestSealApplicationFilterBySeal:

    def test_filter_by_seal_returns_correct_applications(self, user, department, seal, seal_type, borrow_reason, approval_template):
        other_seal = Seal.objects.create(
            name='其他印章', number='SEAL-OTHER', status='active',
            department=department, seal_type=seal_type,
            approval_template=approval_template
        )
        app_seal1 = _create_application(
            applicant=user, department=department, seal=seal,
            borrow_reason=borrow_reason
        )
        app_seal2 = _create_application(
            applicant=user, department=department, seal=other_seal,
            borrow_reason=borrow_reason
        )
        qs = SealApplicationFilter({'seal': seal.pk}, queryset=SealApplication.objects.all()).qs
        assert app_seal1 in qs
        assert app_seal2 not in qs


@pytest.mark.django_db
class TestSealApplicationFilterByApplicant:

    def test_filter_by_applicant_returns_correct_applications(self, user, department, seal, borrow_reason):
        other_user = User.objects.create_user(
            username='otheruser', password='pass123', department=department
        )
        app_user1 = _create_application(
            applicant=user, department=department, seal=seal,
            borrow_reason=borrow_reason
        )
        app_user2 = _create_application(
            applicant=other_user, department=department, seal=seal,
            borrow_reason=borrow_reason
        )
        qs = SealApplicationFilter({'applicant': user.pk}, queryset=SealApplication.objects.all()).qs
        assert app_user1 in qs
        assert app_user2 not in qs


@pytest.mark.django_db
class TestSealApplicationFilterByStartDate:

    def test_filter_by_start_date_returns_applications_on_or_after(self, user, department, seal, borrow_reason):
        today = date.today()
        app_old = _create_application(
            applicant=user, department=department, seal=seal,
            borrow_reason=borrow_reason
        )
        SealApplication.objects.filter(pk=app_old.pk).update(
            created_at=datetime.combine(today - timedelta(days=5), datetime.min.time())
        )
        app_old.refresh_from_db()

        app_new = _create_application(
            applicant=user, department=department, seal=seal,
            borrow_reason=borrow_reason
        )
        SealApplication.objects.filter(pk=app_new.pk).update(
            created_at=datetime.combine(today, datetime.min.time())
        )
        app_new.refresh_from_db()

        filter_date = today - timedelta(days=2)
        qs = SealApplicationFilter({'start_date': filter_date}, queryset=SealApplication.objects.all()).qs
        assert app_new in qs
        assert app_old not in qs

    def test_filter_by_start_date_boundary_inclusive(self, user, department, seal, borrow_reason):
        today = date.today()
        app = _create_application(
            applicant=user, department=department, seal=seal,
            borrow_reason=borrow_reason
        )
        SealApplication.objects.filter(pk=app.pk).update(
            created_at=datetime.combine(today, datetime.min.time())
        )
        app.refresh_from_db()

        qs = SealApplicationFilter({'start_date': today}, queryset=SealApplication.objects.all()).qs
        assert app in qs


@pytest.mark.django_db
class TestSealApplicationFilterByEndDate:

    def test_filter_by_end_date_returns_applications_on_or_before(self, user, department, seal, borrow_reason):
        today = date.today()
        app_old = _create_application(
            applicant=user, department=department, seal=seal,
            borrow_reason=borrow_reason
        )
        SealApplication.objects.filter(pk=app_old.pk).update(
            created_at=datetime.combine(today - timedelta(days=5), datetime.min.time())
        )
        app_old.refresh_from_db()

        app_new = _create_application(
            applicant=user, department=department, seal=seal,
            borrow_reason=borrow_reason
        )
        SealApplication.objects.filter(pk=app_new.pk).update(
            created_at=datetime.combine(today, datetime.min.time())
        )
        app_new.refresh_from_db()

        filter_date = today - timedelta(days=2)
        qs = SealApplicationFilter({'end_date': filter_date}, queryset=SealApplication.objects.all()).qs
        assert app_old in qs
        assert app_new not in qs

    def test_filter_by_end_date_boundary_inclusive(self, user, department, seal, borrow_reason):
        today = date.today()
        app = _create_application(
            applicant=user, department=department, seal=seal,
            borrow_reason=borrow_reason
        )
        SealApplication.objects.filter(pk=app.pk).update(
            created_at=datetime.combine(today, datetime.min.time())
        )
        app.refresh_from_db()

        qs = SealApplicationFilter({'end_date': today}, queryset=SealApplication.objects.all()).qs
        assert app in qs


@pytest.mark.django_db
class TestSealApplicationFilterByBorrowStartDate:

    def test_filter_by_borrow_start_date_returns_gte(self, user, department, seal, borrow_reason):
        today = date.today()
        app_early = _create_application(
            applicant=user, department=department, seal=seal,
            borrow_reason=borrow_reason,
            expected_borrow_date=today - timedelta(days=5)
        )
        app_late = _create_application(
            applicant=user, department=department, seal=seal,
            borrow_reason=borrow_reason,
            expected_borrow_date=today + timedelta(days=5)
        )
        filter_date = today
        qs = SealApplicationFilter(
            {'borrow_start_date': filter_date}, queryset=SealApplication.objects.all()
        ).qs
        assert app_late in qs
        assert app_early not in qs

    def test_filter_by_borrow_start_date_boundary_inclusive(self, user, department, seal, borrow_reason):
        today = date.today()
        app = _create_application(
            applicant=user, department=department, seal=seal,
            borrow_reason=borrow_reason,
            expected_borrow_date=today
        )
        qs = SealApplicationFilter(
            {'borrow_start_date': today}, queryset=SealApplication.objects.all()
        ).qs
        assert app in qs


@pytest.mark.django_db
class TestSealApplicationFilterByBorrowEndDate:

    def test_filter_by_borrow_end_date_returns_lte(self, user, department, seal, borrow_reason):
        today = date.today()
        app_early = _create_application(
            applicant=user, department=department, seal=seal,
            borrow_reason=borrow_reason,
            expected_borrow_date=today - timedelta(days=5)
        )
        app_late = _create_application(
            applicant=user, department=department, seal=seal,
            borrow_reason=borrow_reason,
            expected_borrow_date=today + timedelta(days=5)
        )
        filter_date = today
        qs = SealApplicationFilter(
            {'borrow_end_date': filter_date}, queryset=SealApplication.objects.all()
        ).qs
        assert app_early in qs
        assert app_late not in qs

    def test_filter_by_borrow_end_date_boundary_inclusive(self, user, department, seal, borrow_reason):
        today = date.today()
        app = _create_application(
            applicant=user, department=department, seal=seal,
            borrow_reason=borrow_reason,
            expected_borrow_date=today
        )
        qs = SealApplicationFilter(
            {'borrow_end_date': today}, queryset=SealApplication.objects.all()
        ).qs
        assert app in qs


@pytest.mark.django_db
class TestSealApplicationFilterCombined:

    def test_combined_status_and_department(self, user, department, seal, seal_type, borrow_reason, approval_template):
        other_dept = Department.objects.create(name='其他部门')
        app_match = _create_application(
            applicant=user, department=department, seal=seal,
            borrow_reason=borrow_reason, status='approving'
        )
        app_wrong_status = _create_application(
            applicant=user, department=department, seal=seal,
            borrow_reason=borrow_reason, status='draft'
        )
        app_wrong_dept = _create_application(
            applicant=user, department=other_dept, seal=seal,
            borrow_reason=borrow_reason, status='approving'
        )
        qs = SealApplicationFilter(
            {'status': 'approving', 'department': department.pk},
            queryset=SealApplication.objects.all()
        ).qs
        assert app_match in qs
        assert app_wrong_status not in qs
        assert app_wrong_dept not in qs

    def test_combined_date_range_filters(self, user, department, seal, borrow_reason):
        today = date.today()
        app_in_range = _create_application(
            applicant=user, department=department, seal=seal,
            borrow_reason=borrow_reason,
            expected_borrow_date=today + timedelta(days=3)
        )
        app_before_range = _create_application(
            applicant=user, department=department, seal=seal,
            borrow_reason=borrow_reason,
            expected_borrow_date=today - timedelta(days=5)
        )
        app_after_range = _create_application(
            applicant=user, department=department, seal=seal,
            borrow_reason=borrow_reason,
            expected_borrow_date=today + timedelta(days=10)
        )
        qs = SealApplicationFilter(
            {
                'borrow_start_date': today,
                'borrow_end_date': today + timedelta(days=7),
            },
            queryset=SealApplication.objects.all()
        ).qs
        assert app_in_range in qs
        assert app_before_range not in qs
        assert app_after_range not in qs

    def test_combined_start_date_and_end_date(self, user, department, seal, borrow_reason):
        today = date.today()
        app_in_range = _create_application(
            applicant=user, department=department, seal=seal,
            borrow_reason=borrow_reason
        )
        SealApplication.objects.filter(pk=app_in_range.pk).update(
            created_at=datetime.combine(today - timedelta(days=2), datetime.min.time())
        )
        app_in_range.refresh_from_db()

        app_before = _create_application(
            applicant=user, department=department, seal=seal,
            borrow_reason=borrow_reason
        )
        SealApplication.objects.filter(pk=app_before.pk).update(
            created_at=datetime.combine(today - timedelta(days=10), datetime.min.time())
        )
        app_before.refresh_from_db()

        app_after = _create_application(
            applicant=user, department=department, seal=seal,
            borrow_reason=borrow_reason
        )
        SealApplication.objects.filter(pk=app_after.pk).update(
            created_at=datetime.combine(today + timedelta(days=5), datetime.min.time())
        )
        app_after.refresh_from_db()

        qs = SealApplicationFilter(
            {
                'start_date': today - timedelta(days=5),
                'end_date': today,
            },
            queryset=SealApplication.objects.all()
        ).qs
        assert app_in_range in qs
        assert app_before not in qs
        assert app_after not in qs

    def test_combined_all_filters(self, user, department, seal, borrow_reason, approval_template, approval_node):
        today = date.today()
        app_match = _create_application(
            applicant=user, department=department, seal=seal,
            borrow_reason=borrow_reason, status='approving',
            expected_borrow_date=today + timedelta(days=3),
            approval_template=approval_template,
            current_node=approval_node,
        )
        SealApplication.objects.filter(pk=app_match.pk).update(
            created_at=datetime.combine(today - timedelta(days=1), datetime.min.time())
        )
        app_match.refresh_from_db()

        app_wrong_status = _create_application(
            applicant=user, department=department, seal=seal,
            borrow_reason=borrow_reason, status='draft',
            expected_borrow_date=today + timedelta(days=3),
        )
        SealApplication.objects.filter(pk=app_wrong_status.pk).update(
            created_at=datetime.combine(today - timedelta(days=1), datetime.min.time())
        )
        app_wrong_status.refresh_from_db()

        qs = SealApplicationFilter(
            {
                'status': 'approving',
                'department': department.pk,
                'seal': seal.pk,
                'applicant': user.pk,
                'start_date': today - timedelta(days=5),
                'end_date': today,
                'borrow_start_date': today,
                'borrow_end_date': today + timedelta(days=7),
            },
            queryset=SealApplication.objects.all()
        ).qs
        assert app_match in qs
        assert app_wrong_status not in qs


@pytest.mark.django_db
class TestSealApplicationFilterEmpty:

    def test_empty_filter_returns_all_applications(self, user, department, seal, borrow_reason):
        app1 = _create_application(
            applicant=user, department=department, seal=seal,
            borrow_reason=borrow_reason, status='draft'
        )
        app2 = _create_application(
            applicant=user, department=department, seal=seal,
            borrow_reason=borrow_reason, status='approving'
        )
        app3 = _create_application(
            applicant=user, department=department, seal=seal,
            borrow_reason=borrow_reason, status='completed'
        )
        qs = SealApplicationFilter({}, queryset=SealApplication.objects.all()).qs
        assert qs.count() == 3
        assert app1 in qs
        assert app2 in qs
        assert app3 in qs


@pytest.mark.django_db
class TestSealApplicationFilterNoMatch:

    def test_filter_with_non_matching_status(self, user, department, seal, borrow_reason):
        _create_application(
            applicant=user, department=department, seal=seal,
            borrow_reason=borrow_reason, status='draft'
        )
        _create_application(
            applicant=user, department=department, seal=seal,
            borrow_reason=borrow_reason, status='approving'
        )
        qs = SealApplicationFilter(
            {'status': 'completed'}, queryset=SealApplication.objects.all()
        ).qs
        assert qs.count() == 0

    def test_filter_with_non_matching_department(self, user, department, seal, borrow_reason):
        _create_application(
            applicant=user, department=department, seal=seal,
            borrow_reason=borrow_reason
        )
        other_dept = Department.objects.create(name='不存在的部门')
        qs = SealApplicationFilter(
            {'department': other_dept.pk}, queryset=SealApplication.objects.all()
        ).qs
        assert qs.count() == 0

    def test_filter_with_non_matching_seal(self, user, department, seal, seal_type, borrow_reason, approval_template):
        _create_application(
            applicant=user, department=department, seal=seal,
            borrow_reason=borrow_reason
        )
        other_seal = Seal.objects.create(
            name='不匹配印章', number='SEAL-NOMATCH', status='active',
            department=department, seal_type=seal_type,
            approval_template=approval_template
        )
        qs = SealApplicationFilter(
            {'seal': other_seal.pk}, queryset=SealApplication.objects.all()
        ).qs
        assert qs.count() == 0

    def test_filter_with_non_matching_applicant(self, user, department, seal, borrow_reason):
        _create_application(
            applicant=user, department=department, seal=seal,
            borrow_reason=borrow_reason
        )
        other_user = User.objects.create_user(
            username='nomatch_user', password='pass123', department=department
        )
        qs = SealApplicationFilter(
            {'applicant': other_user.pk}, queryset=SealApplication.objects.all()
        ).qs
        assert qs.count() == 0

    def test_filter_with_non_matching_date_range(self, user, department, seal, borrow_reason):
        today = date.today()
        _create_application(
            applicant=user, department=department, seal=seal,
            borrow_reason=borrow_reason,
            expected_borrow_date=today + timedelta(days=30)
        )
        qs = SealApplicationFilter(
            {
                'borrow_start_date': today,
                'borrow_end_date': today + timedelta(days=7),
            },
            queryset=SealApplication.objects.all()
        ).qs
        assert qs.count() == 0

    def test_filter_with_future_start_date_returns_empty(self, user, department, seal, borrow_reason):
        today = date.today()
        _create_application(
            applicant=user, department=department, seal=seal,
            borrow_reason=borrow_reason
        )
        qs = SealApplicationFilter(
            {'start_date': today + timedelta(days=365)},
            queryset=SealApplication.objects.all()
        ).qs
        assert qs.count() == 0

    def test_filter_with_past_end_date_returns_empty(self, user, department, seal, borrow_reason):
        today = date.today()
        _create_application(
            applicant=user, department=department, seal=seal,
            borrow_reason=borrow_reason
        )
        qs = SealApplicationFilter(
            {'end_date': today - timedelta(days=365)},
            queryset=SealApplication.objects.all()
        ).qs
        assert qs.count() == 0


@pytest.mark.django_db
class TestSealApplicationFilterByCurrentNode:

    def test_filter_by_current_node(self, user, department, seal, borrow_reason, approval_template, approval_node):
        app_with_node = _create_application(
            applicant=user, department=department, seal=seal,
            borrow_reason=borrow_reason, status='approving',
            approval_template=approval_template,
            current_node=approval_node,
        )
        app_no_node = _create_application(
            applicant=user, department=department, seal=seal,
            borrow_reason=borrow_reason, status='draft',
            current_node=None,
        )
        qs = SealApplicationFilter(
            {'current_node': approval_node.pk},
            queryset=SealApplication.objects.all()
        ).qs
        assert app_with_node in qs
        assert app_no_node not in qs
