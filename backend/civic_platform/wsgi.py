"""
WSGI config for civic_platform project.
"""

import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'civic_platform.settings')

application = get_wsgi_application()

try:
    # Learn the examples before the first visitor asks.
    from ai.classifier import get_classifier
    from ai.intents import get_model

    get_classifier()
    get_model()
except Exception:
    pass
