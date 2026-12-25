"""The repair photo check warns about old pictures and never decides anything."""
import io
import tempfile

import numpy as np
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase, override_settings
from PIL import Image

from ai.photo_match import is_same_picture, photo_print

from .models import IssueImage
from .test_handovers import Base


def picture(seed, size=(640, 480), quality=85):
    """A made-up scene of blocks: the same seed gives the same scene."""
    blocks = np.random.default_rng(seed).integers(0, 255, (6, 8, 3), dtype=np.uint8)
    data = io.BytesIO()
    Image.fromarray(blocks).resize(size, Image.Resampling.BICUBIC).save(data, 'JPEG', quality=quality)
    return SimpleUploadedFile('photo.jpg', data.getvalue(), 'image/jpeg')


class PictureTests(SimpleTestCase):
    def test_a_resent_copy_matches_and_another_scene_does_not(self):
        original = photo_print(picture(1))
        self.assertTrue(is_same_picture(original, photo_print(picture(1, (320, 240), 40))))
        self.assertFalse(any(
            is_same_picture(original, photo_print(picture(seed))) for seed in range(2, 40)))

    def test_plain_and_broken_photos_never_match(self):
        plain = io.BytesIO()
        Image.new('RGB', (300, 300), (20, 20, 20)).save(plain, 'JPEG')
        for file in (plain, io.BytesIO(b'not a photo'), None):
            self.assertEqual(photo_print(file), '')
        self.assertFalse(is_same_picture('', ''))


class RepairPhotoTests(Base):
    def setUp(self):
        super().setUp()
        folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(folder.cleanup)
        media = override_settings(MEDIA_ROOT=folder.name)
        media.enable()
        self.addCleanup(media.disable)

    def repaired(self, seed, report_seed=None):
        issue = self.issue()
        if report_seed is not None:
            IssueImage.objects.create(issue=issue, image=picture(report_seed))
        self.take(self.officer, issue)
        self.act(self.officer, issue, 'forward', organization=self.abc.pk)
        return issue, self.act(self.worker, issue, 'finish', photo=picture(seed, (500, 375), 60))

    def test_old_pictures_are_pointed_out_but_the_reporter_decides(self):
        issue, done = self.repaired(1, report_seed=1)
        self.assertEqual(done['verification']['photo_warning'], 'same_as_report')
        self.assertEqual(done['status'], 'resolved')
        closed = self.act(self.asha, issue, 'verify', actually_fixed=True)
        self.assertIn(closed.get('status', closed.get('issue', {}).get('status')), ('closed',))

        self.assertEqual(self.repaired(2, report_seed=3)[1]['verification']['photo_warning'], '')
        self.assertEqual(self.repaired(2)[1]['verification']['photo_warning'], 'used_before')

    def test_a_missing_file_does_not_stop_the_work(self):
        issue = self.issue(before_photo='issues/before/gone.jpg')
        self.take(self.officer, issue)
        self.act(self.officer, issue, 'forward', organization=self.abc.pk)
        done = self.act(self.worker, issue, 'finish', photo=picture(5))
        self.assertEqual((done['status'], done['verification']['photo_warning']), ('resolved', ''))
