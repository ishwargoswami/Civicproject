"""
Create superuser for Django Admin.
Reads DJANGO_SUPERUSER_EMAIL / DJANGO_SUPERUSER_PASSWORD from environment,
or prompts securely if not set. Never overwrites an existing password.
"""
import getpass
import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'civic_platform.settings')
django.setup()

from accounts.models import User


def main():
    email = os.environ.get('DJANGO_SUPERUSER_EMAIL', 'admin@localhost')
    password = os.environ.get('DJANGO_SUPERUSER_PASSWORD')

    admin, created = User.objects.get_or_create(
        email=email,
        defaults={
            'username': os.environ.get('DJANGO_SUPERUSER_USERNAME', 'admin'),
            'first_name': 'Admin',
            'last_name': 'User',
            'role': 'admin',
            'is_staff': True,
            'is_superuser': True,
            'is_active': True,
            'is_verified': True,
        },
    )

    if created:
        if not password:
            password = getpass.getpass(f'Enter password for superuser {email}: ')
        if not password:
            raise ValueError('Superuser password cannot be empty.')
        admin.set_password(password)
        admin.save()
        print(f'Superuser created successfully for {admin.email}.')
    else:
        changed = False
        if not admin.is_staff or not admin.is_superuser:
            admin.is_staff = True
            admin.is_superuser = True
            admin.save()
            changed = True
        if changed:
            print(f'Superuser privileges ensured for {admin.email} (password unchanged).')
        else:
            print(f'Superuser {admin.email} already exists (password unchanged).')


if __name__ == '__main__':
    main()
