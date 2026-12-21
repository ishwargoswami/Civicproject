from datetime import date, timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient, APIRequestFactory, force_authenticate

from transparency.models import BudgetCategory, Department, PublicProject
from transparency.views import update_project_progress

User = get_user_model()


class TransparencyOfficialGateTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.factory = APIRequestFactory()

        self.department = Department.objects.create(
            name='Public Works',
            slug='public-works',
        )
        self.category = BudgetCategory.objects.create(
            name='Roads',
            slug='roads',
        )
        self.project = PublicProject.objects.create(
            name='Sector 7 Resurfacing',
            description='Road resurfacing',
            department=self.department,
            category=self.category,
            budget_allocated='100000.00',
            start_date=date.today(),
            expected_end_date=date.today() + timedelta(days=30),
            status='in_progress',
            progress_percentage=20,
        )

        self.citizen = User.objects.create_user(
            username='tr_citizen',
            email='tr_citizen@example.com',
            password='test-pass-123',
            first_name='Asha',
            last_name='Patel',
            role='citizen',
        )
        self.unverified_official = User.objects.create_user(
            username='tr_unverified',
            email='tr_unverified@example.com',
            password='test-pass-123',
            first_name='Unverified',
            last_name='Official',
            role='official',
            is_verified=False,
            department_name='Public Works',
        )
        self.verified_official = User.objects.create_user(
            username='tr_verified',
            email='tr_verified@example.com',
            password='test-pass-123',
            first_name='Verified',
            last_name='Official',
            role='official',
            is_verified=True,
            department_name='Public Works',
        )
        self.other_dept_official = User.objects.create_user(
            username='tr_other',
            email='tr_other@example.com',
            password='test-pass-123',
            first_name='Other',
            last_name='Official',
            role='official',
            is_verified=True,
            department_name='Sanitation',
        )
        self.admin_user = User.objects.create_user(
            username='tr_admin',
            email='tr_admin@example.com',
            password='test-pass-123',
            first_name='Admin',
            last_name='User',
            role='admin',
            is_verified=False,
        )

    def test_viewset_update_progress_requires_verified_department_official_or_admin(self):
        url = f'/api/transparency/projects/{self.project.pk}/update_progress/'

        for blocked_user in (self.citizen, self.unverified_official, self.other_dept_official):
            self.client.force_authenticate(blocked_user)
            res = self.client.post(url, {'progress_percentage': 50}, format='json')
            self.assertEqual(res.status_code, 403)

        self.client.force_authenticate(self.verified_official)
        ok_official = self.client.post(url, {'progress_percentage': 60}, format='json')
        self.assertEqual(ok_official.status_code, 200)
        self.assertEqual(ok_official.data['project']['progress_percentage'], 60)

        self.client.force_authenticate(self.admin_user)
        ok_admin = self.client.post(url, {'progress_percentage': 80}, format='json')
        self.assertEqual(ok_admin.status_code, 200)
        self.assertEqual(ok_admin.data['project']['progress_percentage'], 80)

    def test_standalone_update_project_progress_requires_verified_official_or_admin(self):
        url = f'/api/transparency/projects/{self.project.pk}/update_progress/'

        for blocked_user in (self.citizen, self.unverified_official, self.other_dept_official):
            req = self.factory.post(url, {'progress_percentage': 55}, format='json')
            force_authenticate(req, user=blocked_user)
            res = update_project_progress(req, pk=self.project.pk)
            self.assertEqual(res.status_code, 403)

        req_ok = self.factory.post(url, {'progress_percentage': 75}, format='json')
        force_authenticate(req_ok, user=self.verified_official)
        res_ok = update_project_progress(req_ok, pk=self.project.pk)
        self.assertEqual(res_ok.status_code, 200)
        self.assertEqual(res_ok.data['project']['progress_percentage'], 75)
