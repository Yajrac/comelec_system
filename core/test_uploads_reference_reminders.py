"""10 MB uploads with photos made smaller in the browser, references in the admin tables, biometrics reminders."""
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import patch

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from Applicants.models import Applicant, ApplicantTransferRequest, ApplicantBiometric, Barangay
from Applicants.test_document_check import AI_ON, reading
from core.reminders import send_reminders

PAGES = dict(PAGE_RATE_LIMIT_REQUESTS=0,
             STORAGES={'default': {'BACKEND': 'django.core.files.storage.InMemoryStorage'},
                       'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'}})


class UploadLimitTests(SimpleTestCase):
    def test_limits_are_ten_megabytes(self):
        from Applicants.document_check import MAX_FILE_SIZE
        self.assertEqual(MAX_FILE_SIZE, 10 * 1024 * 1024)
        for name in ('static/js/input-validation.js', 'static/js/pages/applicant-forms-new_registration-1.js',
                     'static/js/profile-fields.js'):
            source = (Path(settings.BASE_DIR) / name).read_text(encoding='utf-8')
            self.assertIn('10 * 1024 * 1024', source, name)
            self.assertNotIn('5 * 1024 * 1024', source, name)

    def test_photos_are_made_smaller_in_the_browser(self):
        script = (Path(settings.BASE_DIR) / 'static/js/image-compress.js').read_text(encoding='utf-8')
        for text in ("new Set(['valid_id_document', 'photo'])", 'MAX_SIDE = 2000', "'image/jpeg'",
                     'stopImmediatePropagation'):
            self.assertIn(text, script)
        self.assertNotIn('application/pdf', script)  # PDFs are left as they are


@override_settings(**AI_ON)
class TenMegabyteDocumentTests(TestCase):
    @patch('Applicants.document_check.ask_gemini', return_value=reading())
    def test_a_six_megabyte_document_is_accepted(self, ask):
        cache.clear()
        big = SimpleUploadedFile('id.pdf', b'%PDF-1.7 ' + b'0' * (6 * 1024 * 1024), content_type='application/pdf')
        body = self.client.post('/document-check/', {'valid_id_document': big, 'application_type': 'NEW'}).json()
        self.assertNotEqual(body['status'], 'error')

    def test_over_ten_megabytes_is_refused(self):
        huge = SimpleUploadedFile('id.pdf', b'%PDF-1.7 ' + b'0' * (10 * 1024 * 1024 + 10),
                                  content_type='application/pdf')
        body = self.client.post('/document-check/', {'valid_id_document': huge, 'application_type': 'NEW'}).json()
        self.assertEqual(body['status'], 'error')
        self.assertIn('10 MB', body['message'])


@override_settings(**PAGES)
class ReferenceColumnTests(TestCase):
    def setUp(self):
        self.client.force_login(get_user_model().objects.create_superuser(username='refadmin', password='x'))
        self.brgy = Barangay.objects.create(name='Agol')
        self.applicant = Applicant.objects.create(
            lastname='Reyes', firstname='Ana', age=26, sex='Female', birthdate=date(2000, 1, 2), birthplace='X',
            phone='09171234567', brgy=self.brgy, status='APPROVED', verification_status='VERIFIED')
        ApplicantBiometric.objects.create(applicant=self.applicant, biometrics_completed=True, completed=True)
        ApplicantTransferRequest.objects.create(applicant=self.applicant, current_brgy=self.brgy,
                                                new_brgy=self.brgy, status='PENDING')
        self.ref = self.applicant.registration_reference

    def test_applications_table_shows_and_copies_the_reference(self):
        response = self.client.get(reverse('admin-applications'))
        self.assertContains(response, '<th>Reference</th>', html=False)
        self.assertContains(response, f'data-copy="{self.ref}"', count=2)  # the registration and the transfer
        self.assertContains(response, f'{self.ref[:7]}…{self.ref[-4:]}')
        self.assertContains(response, 'js/copy-reference.js')

    def test_search_finds_part_of_the_reference(self):
        response = self.client.get(reverse('admin-applications'), {'search': self.ref[-6:]})
        self.assertEqual(len(response.context['page_obj']), 2)
        response = self.client.get(reverse('admin-applications'), {'search': 'PD-NOTHING'})
        self.assertEqual(len(response.context['page_obj']), 0)

    def test_applicants_table_shows_and_searches_the_reference(self):
        response = self.client.get(reverse('admin-applicants'), {'search': self.ref[3:12]})
        self.assertContains(response, f'data-copy="{self.ref}"')
        self.assertEqual(len(response.context['history_rows']), 2)


@override_settings(**PAGES)
class BiometricsReminderTests(TestCase):
    def setUp(self):
        self.today = timezone.localdate()
        self.brgy = Barangay.objects.create(name='Agol')

    def waiting(self, last_day, **extra):
        values = dict(lastname='Reyes', firstname='Ana', age=26, sex='Female', birthdate=date(2000, 1, 2),
                      birthplace='X', phone='09171234567', brgy=self.brgy, status='APPROVED',
                      verification_status='BIOMETRICS_PENDING', office_visit_date=last_day)
        values.update(extra)
        return Applicant.objects.create(**values)

    @patch('core.views.send_sms', return_value=True)
    def test_last_day_reminder_is_sent_once(self, send):
        applicant = self.waiting(self.today)
        self.assertEqual(send_reminders(self.today)['last_day'], 1)
        self.assertIn('last day', send.call_args[0][1])
        self.assertIn(applicant.registration_reference, send.call_args[0][1])
        self.assertEqual(send_reminders(self.today)['last_day'], 0)
        self.assertEqual(send.call_count, 1)

    @patch('core.views.send_sms', return_value=True)
    def test_follow_up_three_days_after_the_window(self, send):
        self.waiting(self.today - timedelta(days=2))
        self.assertEqual(send_reminders(self.today)['followup'], 0)               # too early
        self.assertEqual(send_reminders(self.today + timedelta(days=1))['followup'], 1)
        self.assertIn('not yet completed', send.call_args[0][1])
        self.assertEqual(send_reminders(self.today + timedelta(days=2))['followup'], 0)  # only once

    @patch('core.views.send_sms', return_value=True)
    def test_no_reminders_once_done_or_stopped(self, send):
        self.waiting(self.today, verification_status='VERIFIED')
        self.waiting(self.today, is_active=False, lastname='Off')
        self.waiting(self.today, status='DISAPPROVED', lastname='No')
        self.assertEqual(send_reminders(self.today), {'last_day': 0, 'followup': 0, 'failed': 0})
        send.assert_not_called()

    @patch('core.views.send_sms', return_value=True)
    def test_old_records_are_never_texted(self, send):
        self.waiting(self.today - timedelta(days=30))
        self.assertEqual(send_reminders(self.today)['followup'], 0)
        send.assert_not_called()

    @patch('core.views.send_sms', return_value=False)
    def test_failed_sms_is_tried_again_the_next_day(self, send):
        applicant = self.waiting(self.today - timedelta(days=3))
        self.assertEqual(send_reminders(self.today)['failed'], 1)
        applicant.refresh_from_db()
        self.assertIsNone(applicant.visit_followup_sent_at)

    @patch('core.views.send_sms', return_value=True)
    def test_a_new_window_gets_new_reminders(self, send):
        from core.scheduling import assign_office_appointment
        applicant = self.waiting(self.today)
        send_reminders(self.today)
        assign_office_appointment(applicant)
        applicant.refresh_from_db()
        self.assertIsNone(applicant.visit_reminder_sent_at)

    @patch('core.views.send_sms')
    def test_dry_run_sends_nothing(self, send):
        self.waiting(self.today)
        self.assertEqual(send_reminders(self.today, dry_run=True)['last_day'], 1)
        send.assert_not_called()
