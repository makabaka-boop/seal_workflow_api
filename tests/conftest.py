import os
import sys
import django
from django.conf import settings
from pathlib import Path
from unittest.mock import MagicMock


def _setup_mock_modules():
    mock_modules = [
        'users',
        'users.models',
        'users.permissions',
        'seals',
        'seals.models',
        'workflow',
        'workflow.models',
        'audit',
        'audit.models',
    ]
    
    for module_path in mock_modules:
        if module_path not in sys.modules:
            mock_module = MagicMock()
            sys.modules[module_path] = mock_module
    
    users_models = sys.modules['users.models']
    users_models.User = MagicMock
    users_models.Department = MagicMock
    
    seals_models = sys.modules['seals.models']
    seals_models.Seal = MagicMock
    seals_models.BorrowReason = MagicMock
    
    workflow_models = sys.modules['workflow.models']
    workflow_models.ApprovalTemplate = MagicMock
    workflow_models.ApprovalNode = MagicMock
    
    audit_models = sys.modules['audit.models']
    audit_models.AuditLog = MagicMock
    audit_models.AuditLog.log = MagicMock()


def pytest_configure():
    if not settings.configured:
        _setup_mock_modules()
        
        current_dir = Path(__file__).resolve().parent.parent
        parent_dir = current_dir.parent
        
        if str(parent_dir) not in sys.path:
            sys.path.insert(0, str(parent_dir))
        
        app_dir_name = current_dir.name
        
        if app_dir_name != 'applications':
            import importlib
            spec = importlib.util.spec_from_file_location(
                'applications',
                str(current_dir / '__init__.py'),
                submodule_search_locations=[str(current_dir)]
            )
            module = importlib.util.module_from_spec(spec)
            sys.modules['applications'] = module
            spec.loader.exec_module(module)
        
        os.environ['DJANGO_SETTINGS_MODULE'] = 'applications.tests.test_settings'
        django.setup()
