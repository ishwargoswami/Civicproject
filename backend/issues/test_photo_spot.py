"""Photos count only when they were taken live, at the place of the problem."""
from rest_framework.test import APIClient

from .models import Issue
from .test_handovers import AHMEDABAD, Base, photo, spot

NEAR = (AHMEDABAD[0] + 0.001, AHMEDABAD[1])  # about 110 m north
FAR = (AHMEDABAD[0] + 0.01, AHMEDABAD[1])  # about 1.1 km north


class PhotoSpotTests(Base):
    def report(self, images, spots, status=201, **extra):
        res = APIClient().post('/api/issues/', {
            'title': 'Garbage', 'description': 'Not collected', 'category': 'garbage',
            'latitude': AHMEDABAD[0], 'longitude': AHMEDABAD[1],
            'images': images, 'photo_spot': spots, **extra,
        }, format='multipart')
        self.assertEqual(res.status_code, status, res.data)
        return res.data

    def test_a_report_needs_the_place_of_every_photo(self):
        data = self.report([photo(), photo()], [spot(AHMEDABAD), spot(NEAR)])
        self.assertEqual(len(data['images']), 2)
        self.assertNotIn('photo_spot', data)
        self.report([photo()], [], status=400)
        self.report([photo(), photo()], [spot(AHMEDABAD)], status=400)
        self.report([photo(), photo()], [spot(AHMEDABAD), spot(FAR)], status=400)
        self.assertEqual(Issue.objects.count(), 1)

    def test_a_photo_from_elsewhere_or_without_gps_is_refused(self):
        self.assertIn('1.1 km', str(self.report([photo()], [spot(FAR)], status=400)))
        # Saying "I am unsure where I am" must not open the door.
        for wrong in (spot(FAR, 5000), spot(AHMEDABAD, 5000), 'nan,nan,nan', '1,2', 'x', '95,0,1',
                      spot(AHMEDABAD, 'nan'), spot(AHMEDABAD, -1)):
            self.report([photo()], [wrong], status=400)

    def test_a_report_without_a_photo_still_works(self):
        res = APIClient().post('/api/issues/', {
            'title': 'Garbage', 'description': 'Not collected', 'category': 'garbage',
            'latitude': AHMEDABAD[0], 'longitude': AHMEDABAD[1]}, format='json')
        self.assertEqual(res.status_code, 201, res.data)

    def test_no_other_way_to_add_a_photo(self):
        issue = self.issue()
        res = self.client_for(self.asha).patch(
            f'/api/issues/{issue.pk}/', {'before_photo': photo()}, format='multipart')
        self.assertEqual(res.status_code, 200)
        issue.refresh_from_db()
        self.assertFalse(issue.before_photo)

    def test_repair_photos_follow_the_same_rule(self):
        issue = self.with_abc()
        self.act(self.worker, issue, 'finish', status=400, photo=photo(), photo_spot=spot(FAR))
        self.act(self.worker, issue, 'finish', status=400, photo=photo(), photo_spot='')
        self.act(self.worker, issue, 'finish', photo=photo(), photo_spot=spot(NEAR))
        self.act(self.asha, issue, 'verify', status=400, actually_fixed='false',
                 photo=photo(), photo_spot=spot(FAR))
        self.act(self.asha, issue, 'verify', actually_fixed='false', photo=photo())

        issue = self.issue()
        self.take(self.officer, issue)
        send = {'status': 'resolved', 'after_photo': photo(), 'photo_spot': spot(FAR)}
        url = f'/api/issues/{issue.pk}/update_status/'
        officer = self.client_for(self.officer)
        self.assertEqual(officer.post(url, send, format='multipart').status_code, 400)
        send.update(after_photo=photo(), photo_spot=spot(NEAR))
        self.assertEqual(officer.post(url, send, format='multipart').status_code, 200)

    def test_an_old_report_without_a_pin_can_still_be_finished(self):
        issue = self.with_abc(place=None)
        self.act(self.worker, issue, 'finish', photo=photo(), photo_spot=spot(FAR))
