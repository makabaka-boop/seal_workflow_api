from unittest.mock import patch, MagicMock
from django.test import TestCase
from django.utils import timezone
from datetime import date, timedelta

from .base import BaseTestCase


class SealApplicationFilterTest(BaseTestCase):
    def setUp(self):
        super().setUp()
        self.patcher = patch.multiple(
            'applications.filters',
            SealApplication=MagicMock(),
        )
        self.patcher.start()
        self.addCleanup(self.patcher.stop)

    def test_filter_fields_exist(self):
        from applications.filters import SealApplicationFilter
        
        filter_set = SealApplicationFilter(data={})
        filter_fields = list(filter_set.filters.keys())
        
        expected_fields = [
            'department', 'seal', 'applicant', 'current_node', 'status',
            'start_date', 'end_date', 'borrow_start_date', 'borrow_end_date'
        ]
        
        for field in expected_fields:
            self.assertIn(field, filter_fields)

    def test_filter_by_department(self):
        from applications.filters import SealApplicationFilter
        
        data = {'department': 1}
        filter_set = SealApplicationFilter(data=data)
        
        self.assertTrue(filter_set.is_valid())
        self.assertIn('department', filter_set.form.cleaned_data)
        self.assertEqual(filter_set.form.cleaned_data['department'], 1)

    def test_filter_by_seal(self):
        from applications.filters import SealApplicationFilter
        
        data = {'seal': 1}
        filter_set = SealApplicationFilter(data=data)
        
        self.assertTrue(filter_set.is_valid())
        self.assertIn('seal', filter_set.form.cleaned_data)
        self.assertEqual(filter_set.form.cleaned_data['seal'], 1)

    def test_filter_by_applicant(self):
        from applications.filters import SealApplicationFilter
        
        data = {'applicant': 1}
        filter_set = SealApplicationFilter(data=data)
        
        self.assertTrue(filter_set.is_valid())
        self.assertIn('applicant', filter_set.form.cleaned_data)
        self.assertEqual(filter_set.form.cleaned_data['applicant'], 1)

    def test_filter_by_status(self):
        from applications.filters import SealApplicationFilter
        
        data = {'status': 'draft'}
        filter_set = SealApplicationFilter(data=data)
        
        self.assertTrue(filter_set.is_valid())
        self.assertIn('status', filter_set.form.cleaned_data)
        self.assertEqual(filter_set.form.cleaned_data['status'], 'draft')

    def test_filter_by_date_range(self):
        from applications.filters import SealApplicationFilter
        
        start_date = self.today - timedelta(days=30)
        end_date = self.today
        
        data = {
            'start_date': start_date.isoformat(),
            'end_date': end_date.isoformat()
        }
        filter_set = SealApplicationFilter(data=data)
        
        self.assertTrue(filter_set.is_valid())
        self.assertIn('start_date', filter_set.form.cleaned_data)
        self.assertIn('end_date', filter_set.form.cleaned_data)

    def test_filter_by_borrow_date_range(self):
        from applications.filters import SealApplicationFilter
        
        borrow_start_date = self.today - timedelta(days=7)
        borrow_end_date = self.today + timedelta(days=7)
        
        data = {
            'borrow_start_date': borrow_start_date.isoformat(),
            'borrow_end_date': borrow_end_date.isoformat()
        }
        filter_set = SealApplicationFilter(data=data)
        
        self.assertTrue(filter_set.is_valid())
        self.assertIn('borrow_start_date', filter_set.form.cleaned_data)
        self.assertIn('borrow_end_date', filter_set.form.cleaned_data)

    def test_filter_meta_model(self):
        from applications.filters import SealApplicationFilter
        from applications.models import SealApplication
        
        self.assertEqual(SealApplicationFilter.Meta.model, SealApplication)
