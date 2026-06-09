import os
import sys

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
STUBS_DIR = os.path.join(TESTS_DIR, 'stubs')
APP_DIR = os.path.dirname(TESTS_DIR)
PARENT_DIR = os.path.dirname(APP_DIR)

if STUBS_DIR not in sys.path:
    sys.path.insert(0, STUBS_DIR)
if PARENT_DIR not in sys.path:
    sys.path.insert(0, PARENT_DIR)

import seal_workflow_api as _app_module
sys.modules['applications'] = _app_module

SECRET_KEY = 'test-secret-key-for-unit-tests-only'
DEBUG = True

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': ':memory:',
    }
}

INSTALLED_APPS = [
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'rest_framework',
    'django_filters',
    'users',
    'seals',
    'workflow',
    'audit',
    'applications',
]

AUTH_USER_MODEL = 'users.User'

REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': [
        'rest_framework.authentication.SessionAuthentication',
    ],
    'DEFAULT_PERMISSION_CLASSES': [
        'rest_framework.permissions.IsAuthenticated',
    ],
}

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

ROOT_URLCONF = 'applications.urls'

MIGRATION_MODULES = {
    'users': None,
    'seals': None,
    'workflow': None,
    'audit': None,
    'applications': None,
}
