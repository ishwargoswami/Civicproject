"""
WSGI config for civic_platform project.
"""

import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'civic_platform.settings')

application = get_wsgi_application()

try:
    from ai.classifier import get_classifier

    get_classifier()
except Exception:
    pass
