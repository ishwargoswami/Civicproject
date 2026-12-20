#!/usr/bin/env python
"""
Create a superuser for the Django admin.
Reads DJANGO_SUPERUSER_EMAIL / DJANGO_SUPERUSER_PASSWORD from environment,
or prompts securely if not set.
"""
import getpass
import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

import django

# Setup Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'civic_platform.settings')
django.setup()

from accounts.models import User


def create_superuser():
    """Create a superuser if one doesn't exist"""
    email = os.environ.get('DJANGO_SUPERUSER_EMAIL', 'admin@example.com')
    username = os.environ.get('DJANGO_SUPERUSER_USERNAME', 'admin')

    if User.objects.filter(email=email).exists():
        print(f'Superuser with email {email} already exists.')
        return

    password = os.environ.get('DJANGO_SUPERUSER_PASSWORD') or getpass.getpass(
        f'Enter password for superuser {email}: '
    )
    if not password:
        raise ValueError('Superuser password cannot be empty.')

    user = User.objects.create_user(
        username=username,
        email=email,
        first_name='Admin',
        last_name='User',
        password=password,
        role='admin',
        is_staff=True,
        is_superuser=True,
        is_verified=True,
    )

    print(f'Created superuser {user.email} (role: {user.role}).')


if __name__ == '__main__':
    create_superuser()
