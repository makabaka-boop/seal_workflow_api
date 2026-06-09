"""
Test settings module.

The production project ships only as a Django app named ``applications`` and
depends on several sibling apps (``users``, ``seals``, ``workflow``,
``audit``) that are not present in this repository. To make the tests
self-contained we ship lightweight stub apps under ``tests/stubs`` that mirror
just enough of the public API surface used by ``applications`` to exercise
its core business logic.
"""

import os
import sys


TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
STUBS_DIR = os.path.join(TESTS_DIR, 'stubs')
APP_DIR = os.path.dirname(TESTS_DIR)
PARENT_DIR = os.path.dirname(APP_DIR)

# Make the stub apps importable as top-level packages.
if STUBS_DIR not in sys.path:
    sys.path.insert(0, STUBS_DIR)

# The real production app lives at ``seal_workflow_api/`` but is registered
# in INSTALLED_APPS under the label ``applications``. We expose it under that
# label by aliasing the package import.
if PARENT_DIR not in sys.path:
    sys.path.insert(0, PARENT_DIR)

import seal_workflow_api as _app_module  # noqa: E402

# Expose the production app under the ``applications`` import label that
# Django uses internally (the original project's INSTALLED_APPS entry).
# We only alias the package itself so that submodule imports such as
# ``applications.models`` are resolved lazily by Python's import system,
# AFTER Django has finished setting up its app registry.
sys.modules.setdefault('applications', _app_module)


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
    'DEFAULT_AUTHENTICATION_CLASSES': (
        'rest_framework.authentication.SessionAuthentication',
    ),
    'DEFAULT_PERMISSION_CLASSES': (
        'rest_framework.permissions.IsAuthenticated',
    ),
}

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# Use in-memory migrations for the application app so we don't need to run
# the (heavyweight) migrations from the original project. The stub apps
# provide their own minimal models and rely on Django's create-from-model
# behaviour as well.
MIGRATION_MODULES = {
    'users': None,
    'seals': None,
    'workflow': None,
    'audit': None,
    'applications': None,
}

USE_TZ = True
TIME_ZONE = 'UTC'
