"""Officer sends an SMS when the selfie does not match the ID; the application stays pending."""
from datetime import date
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from Applicants.models import Applicant, Barangay
from core.face_mismatch import face_mismatch_message

STORAGE = {'default': {'BACKEND': 'django.core.files.storage.InMemoryStorage'},
           'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'}}


@override_settings(STORAGES=STORAGE, PAGE_RATE_LIMIT_REQUESTS=0)
class FaceMismatchSmsTests(TestCase):
    def setUp(self):
        self.officer = get_user_model().objects.create_superuser(username='officer', password='x')
        self.client.force_login(self.officer)
        self.applicant = Applicant.objects.create(
            lastname='Diaz', firstname='Maria', age=26, sex='Female', birthdate=date(2000, 1, 2),
            birthplace='Pio Duran', phone='09171234567', brgy=Barangay.objects.create(name='Agol'),
            status='PENDING', valid_id_type='PHILSYS',
            valid_id_document=SimpleUploadedFile('id.jpg', b'x', content_type='image/jpeg'))
        self.url = reverse('admin-face-mismatch-sms', args=[self.applicant.pk])
        self.detail = reverse('admin-application-new-detail', args=[self.applicant.pk])

    def test_message(self):
        text = face_mismatch_message(self.applicant)
        self.assertIn('Hi Maria Diaz', text)
        self.assertIn('does not match the photo on your ID', text)
        self.assertIn('visit the Pio Duran Registration Office with your valid ID', text)

    def test_button_shown_while_pending(self):
        self.assertContains(self.client.get(self.detail), 'Face does not match: send SMS')

    @patch('core.views.send_sms', return_value=True)
    def test_sends_once_and_keeps_the_application_pending(self, send):
        response = self.client.post(self.url)
        self.assertRedirects(response, self.detail, fetch_redirect_response=False)
        self.applicant.refresh_from_db()
        self.assertIsNotNone(self.applicant.face_mismatch_sms_at)
        self.assertEqual(self.applicant.face_mismatch_sms_by, self.officer)
        self.assertEqual(self.applicant.status, 'PENDING')
        self.assertEqual(send.call_count, 1)
        self.client.post(self.url)
        self.assertEqual(send.call_count, 1)  # never twice
        page = self.client.get(self.detail)
        self.assertContains(page, 'SMS sent on')
        self.assertNotContains(page, 'Face does not match: send SMS')
        self.assertContains(self.client.get(reverse('admin-applications')), 'Face mismatch')

    @patch('core.views.send_sms', return_value=False)
    def test_failed_sms_is_not_recorded(self, send):
        self.client.post(self.url)
        self.applicant.refresh_from_db()
        self.assertIsNone(self.applicant.face_mismatch_sms_at)
        self.assertContains(self.client.get(self.detail), 'The SMS was not sent')

    @patch('core.views.send_sms', return_value=True)
    def test_not_for_decided_applications(self, send):
        Applicant.objects.filter(pk=self.applicant.pk).update(status='DISAPPROVED')
        self.client.post(self.url)
        send.assert_not_called()
        self.assertNotContains(self.client.get(self.detail), 'Face does not match: send SMS')

    @patch('core.views.send_sms', return_value=True)
    def test_only_superusers_and_post(self, send):
        self.assertEqual(self.client.get(self.url).status_code, 405)
        staff = get_user_model().objects.create_user(username='staff', password='x', is_staff=True)
        self.client.force_login(staff)
        self.client.post(self.url)
        send.assert_not_called()
