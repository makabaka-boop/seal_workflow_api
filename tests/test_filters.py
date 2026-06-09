import pytest
from datetime import date, timedelta
from tests.models import SealApplication, Seal


@pytest.mark.django_db
class TestSealApplicationFilter:

    def test_filter_by_status(self, draft_application, approving_application, borrowed_application):
        draft_qs = SealApplication.objects.filter(status='draft')
        approving_qs = SealApplication.objects.filter(status='approving')
        borrowed_qs = SealApplication.objects.filter(status='borrowed')
        
        assert draft_qs.count() == 1
        assert draft_qs.first() == draft_application
        assert approving_qs.count() == 1
        assert approving_qs.first() == approving_application
        assert borrowed_qs.count() == 1
        assert borrowed_qs.first() == borrowed_application

    def test_filter_by_seal(self, draft_application, seal, seal_type, department, borrow_reason, normal_user):
        another_seal = Seal.objects.create(
            name='财务章',
            number='SEAL-003',
            seal_type=seal_type,
            department=department,
            status='active'
        )
        another_app = SealApplication.objects.create(
            applicant=normal_user,
            department=department,
            seal=another_seal,
            borrow_reason=borrow_reason,
            reason_detail='另一个申请',
            expected_borrow_date=date.today(),
            expected_return_date=date.today() + timedelta(days=1),
            status='draft'
        )
        qs = SealApplication.objects.filter(seal=seal)
        assert qs.count() >= 1
        assert draft_application in qs
        assert another_app not in qs

    def test_filter_by_applicant(self, draft_application, normal_user, department, seal, borrow_reason):
        other_user = type(normal_user).objects.create_user(
            username='otheruser',
            password='pass',
            department=department
        )
        other_app = SealApplication.objects.create(
            applicant=other_user,
            department=department,
            seal=seal,
            borrow_reason=borrow_reason,
            reason_detail='其他人的申请',
            expected_borrow_date=date.today(),
            expected_return_date=date.today() + timedelta(days=1),
            status='draft'
        )
        qs = SealApplication.objects.filter(applicant=normal_user)
        assert draft_application in qs
        assert other_app not in qs

    def test_filter_by_date_range(self, draft_application, normal_user, department, seal, borrow_reason):
        old_app = SealApplication.objects.create(
            applicant=normal_user,
            department=department,
            seal=seal,
            borrow_reason=borrow_reason,
            reason_detail='旧申请',
            expected_borrow_date=date.today() - timedelta(days=30),
            expected_return_date=date.today() - timedelta(days=27),
            status='completed'
        )
        recent_qs = SealApplication.objects.filter(
            expected_borrow_date__gte=date.today() - timedelta(days=7)
        )
        assert draft_application in recent_qs

    def test_is_deleted_filter_excludes_soft_deleted(self, draft_application):
        draft_application.delete()
        active_qs = SealApplication.objects.filter(is_deleted=False)
        deleted_qs = SealApplication.objects.filter(is_deleted=True)
        assert draft_application not in active_qs
        assert draft_application in deleted_qs
