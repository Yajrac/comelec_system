"""Deactivating a voter registration (RA 8189, Sec. 27) and making it active again by reactivation."""
from datetime import date
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse

from Applicants.models import Applicant, ApplicantBiometric, Barangay, VoterDeactivation
from Applicants.status import registration_status


@override_settings(PAGE_RATE_LIMIT_REQUESTS=0,
                   STORAGES={'default': {'BACKEND': 'django.core.files.storage.InMemoryStorage'},
                             'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'}})
class DeactivationTests(TestCase):
    def setUp(self):
        self.officer = get_user_model().objects.create_superuser(username='deactofficer', password='x')
        self.client.force_login(self.officer)
        self.brgy = Barangay.objects.create(name='Agol')
        self.applicant = Applicant.objects.create(
            lastname='Reyes', firstname='Ana', age=26, sex='Female', birthdate=date(2000, 1, 2), birthplace='X',
            phone='09171234567', brgy=self.brgy, status='APPROVED', verification_status='VERIFIED', is_active=True)
        ApplicantBiometric.objects.create(applicant=self.applicant, biometrics_completed=True, completed=True)
        self.url = reverse('admin-deactivate-applicant', args=[self.applicant.pk])
        self.back = reverse('admin-applicants')

    def deactivate(self, **extra):
        data = {'reason': 'FAILED_TO_VOTE', 'notes': 'Did not vote in 2025 and 2028', 'confirm_text': 'DEACTIVATE',
                'next': self.back}
        data.update(extra)
        return self.client.post(self.url, data)

    @patch('core.views.send_sms', return_value=True)
    def test_deactivate_records_who_why_and_texts_the_voter(self, send):
        response = self.deactivate()
        self.assertRedirects(response, self.back, fetch_redirect_response=False)
        self.applicant.refresh_from_db()
        self.assertFalse(self.applicant.is_active)
        record = VoterDeactivation.objects.get()
        self.assertEqual((record.reason, record.officer, record.notes),
                         ('FAILED_TO_VOTE', self.officer, 'Did not vote in 2025 and 2028'))
        message = send.call_args[0][1]
        self.assertIn('two successive regular elections', message)
        self.assertIn('Reactivation', message)

    @patch('core.views.send_sms', return_value=True)
    def test_wrong_word_or_missing_reason_does_nothing(self, send):
        self.deactivate(confirm_text='deactivate')
        self.deactivate(reason='')
        self.applicant.refresh_from_db()
        self.assertTrue(self.applicant.is_active)
        self.assertFalse(VoterDeactivation.objects.exists())
        send.assert_not_called()

    @patch('core.views.send_sms', side_effect=RuntimeError('provider down'))
    def test_sms_failure_does_not_undo_it(self, send):
        self.deactivate()
        self.applicant.refresh_from_db()
        self.assertFalse(self.applicant.is_active)

    @patch('core.views.send_sms', return_value=True)
    def test_applicants_page_standing_filter_and_banner(self, send):
        page = self.client.get(self.back)
        self.assertContains(page, 'data-deactivate-voter')
        self.assertContains(page, 'id="deactivateVoterDialog"')
        self.deactivate()
        self.assertEqual(len(self.client.get(self.back).context['history_rows']), 0)        # active only by default
        rows = self.client.get(self.back, {'standing': 'deactivated'})
        self.assertEqual(len(rows.context['history_rows']), 1)
        self.assertContains(rows, '>Deactivated</span>')
        detail = self.client.get(reverse('admin-applicant-detail', args=[self.applicant.pk]))
        self.assertContains(detail, 'Deactivated registration.')
        self.assertContains(detail, 'Did not vote in two successive preceding regular elections')

    @patch('core.views.send_sms', return_value=True)
    def test_check_status_explains_and_reactivation_restores(self, send):
        self.deactivate()
        self.applicant.refresh_from_db()
        rows, note = registration_status(self.applicant)
        self.assertEqual(rows[0][1], 'Deactivated')
        self.assertIn('Application for Reactivation', note)
        from core.views import approve_applicant_for_biometrics
        approve_applicant_for_biometrics(self.applicant, 'Reactivation approved', 'Visit the office.')
        self.applicant.refresh_from_db()
        self.assertTrue(self.applicant.is_active)
        self.assertIsNotNone(VoterDeactivation.objects.get().reactivated_at)
        self.assertIsNone(self.applicant.current_deactivation)

    @patch('core.views.send_sms', return_value=True)
    def test_municipal_report_counts_deactivated(self, send):
        self.deactivate()
        response = self.client.get(reverse('admin-reports'))
        agol = next(row for row in response.context['barangay_report'] if row['name'] == 'Agol')
        self.assertEqual(agol['deactivated'], 1)
        self.assertContains(response, '<th class="text-center">Deactivated</th>', html=False)
