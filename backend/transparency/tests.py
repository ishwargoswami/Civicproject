from datetime import date, timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from transparency.models import BudgetCategory, Department, PublicProject

User = get_user_model()


class TransparencyOfficialGateTests(TestCase):
    def setUp(self):
        self.client = APIClient()

        self.department = Department.objects.create(
            name='Public Works',
            slug='public-works',
        )
        self.other_department = Department.objects.create(
            name='Sanitation',
            slug='sanitation',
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

    def test_generic_patch_and_delete_enforces_department_ownership_and_admin_exempt(self):
        detail_url = f'/api/transparency/projects/{self.project.pk}/'

        # Other-department verified official, unverified official, and citizen get 403 on PATCH & DELETE
        for blocked_user in (self.other_dept_official, self.unverified_official, self.citizen):
            self.client.force_authenticate(blocked_user)
            patch_res = self.client.patch(detail_url, {'progress_percentage': 99}, format='json')
            self.assertEqual(patch_res.status_code, 403)
            del_res = self.client.delete(detail_url)
            self.assertEqual(del_res.status_code, 403)

        # Own-department verified official cannot reassign project to another department
        self.client.force_authenticate(self.verified_official)
        reassign_res = self.client.patch(
            detail_url, {'department': self.other_department.pk}, format='json'
        )
        self.assertEqual(reassign_res.status_code, 403)

        # Own-department verified official succeeds on PATCH (200)
        own_patch = self.client.patch(detail_url, {'progress_percentage': 70}, format='json')
        self.assertEqual(own_patch.status_code, 200)
        self.assertEqual(own_patch.data['progress_percentage'], 70)

        # Admin (even without department_name) succeeds on PATCH (200) and DELETE (204)
        self.client.force_authenticate(self.admin_user)
        admin_patch = self.client.patch(detail_url, {'progress_percentage': 90}, format='json')
        self.assertEqual(admin_patch.status_code, 200)
        self.assertEqual(admin_patch.data['progress_percentage'], 90)

        admin_del = self.client.delete(detail_url)
        self.assertEqual(admin_del.status_code, 204)

    def test_create_project_validates_department_ownership(self):
        list_url = '/api/transparency/projects/'
        payload = {
            'name': 'Water Main Upgrade',
            'description': 'Replace old pipes',
            'department': self.department.pk,
            'category': self.category.pk,
            'budget_allocated': '50000.00',
            'start_date': date.today().isoformat(),
            'expected_end_date': (date.today() + timedelta(days=45)).isoformat(),
        }

        # Other-department official cannot create under Public Works
        self.client.force_authenticate(self.other_dept_official)
        res_other = self.client.post(list_url, payload, format='json')
        self.assertEqual(res_other.status_code, 403)

        # Unverified official and citizen cannot create
        for blocked_user in (self.unverified_official, self.citizen):
            self.client.force_authenticate(blocked_user)
            res = self.client.post(list_url, payload, format='json')
            self.assertEqual(res.status_code, 403)

        # Own-department verified official can create
        self.client.force_authenticate(self.verified_official)
        res_own = self.client.post(list_url, payload, format='json')
        self.assertEqual(res_own.status_code, 201)

        # Admin can create for any department
        self.client.force_authenticate(self.admin_user)
        admin_payload = {**payload, 'name': 'Admin Project', 'department': self.other_department.pk}
        res_admin = self.client.post(list_url, admin_payload, format='json')
        self.assertEqual(res_admin.status_code, 201)
