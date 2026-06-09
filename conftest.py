import os
import sys


def pytest_configure(config):
    app_dir = os.path.dirname(os.path.abspath(__file__))
    tests_dir = os.path.join(app_dir, 'tests')
    stubs_dir = os.path.join(tests_dir, 'stubs')
    parent_dir = os.path.dirname(app_dir)

    if stubs_dir not in sys.path:
        sys.path.insert(0, stubs_dir)
    if parent_dir not in sys.path:
        sys.path.insert(0, parent_dir)

    import seal_workflow_api as _app_module
    sys.modules['applications'] = _app_module

    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'tests.settings')

    import django
    django.setup()
