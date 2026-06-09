import django_filters
from .models import SealApplication


class SealApplicationFilter(django_filters.FilterSet):
    start_date = django_filters.DateFilter(field_name='created_at', lookup_expr='date__gte')
    end_date = django_filters.DateFilter(field_name='created_at', lookup_expr='date__lte')
    borrow_start_date = django_filters.DateFilter(field_name='expected_borrow_date', lookup_expr='gte')
    borrow_end_date = django_filters.DateFilter(field_name='expected_borrow_date', lookup_expr='lte')

    class Meta:
        model = SealApplication
        fields = ['department', 'seal', 'applicant', 'current_node', 'status',
                  'start_date', 'end_date', 'borrow_start_date', 'borrow_end_date']
