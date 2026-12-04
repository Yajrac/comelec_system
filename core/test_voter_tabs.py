"""All / Regular / SK tabs on the Applications, Applicants and Barangay applicants pages."""
from datetime import date
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse

from Applicants.models import Applicant, ApplicantBiometric, ApplicantTransferRequest, Barangay


@patch('Applicants.eligibility.today', new=lambda: date(2028, 5, 8))  # SK = age today (fixed for tests)
@override_settings(VOTER_ELECTION_DATE="2028-05-08", PAGE_RATE_LIMIT_REQUESTS=0,
                   STORAGES={'default': {'BACKEND': 'django.core.files.storage.InMemoryStorage'},
                             'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'}})
class VoterTabTests(TestCase):
    def setUp(self):
        self.client.force_login(get_user_model().objects.create_superuser(username='tabadmin', password='x'))
        self.brgy = Barangay.objects.create(name='Agol')
        self.youth = self.make('Youth', date(2012, 1, 10), 'PENDING')      # 16 "today": SK
        self.adult = self.make('Adult', date(1999, 1, 10), 'APPROVED')     # regular
        self.senior = self.make('Senior', date(1960, 1, 10), 'APPROVED')   # regular
        ApplicantTransferRequest.objects.create(applicant=self.youth, current_brgy=self.brgy, new_brgy=self.brgy,
                                                status='APPROVED')

    def make(self, lastname, born, status):
        applicant = Applicant.objects.create(
            lastname=lastname, firstname='Ana', age=20, sex='Female', birthdate=born, birthplace='X',
            phone='09171234567', brgy=self.brgy, status='APPROVED' if status == 'APPROVED' else status,
            verification_status='VERIFIED', is_active=True)
        ApplicantBiometric.objects.create(applicant=applicant, biometrics_completed=True, completed=True)
        return applicant

    def counts(self, response):
        return {tab['code']: tab['count'] for tab in response.context['voter_tabs']}

    def names(self, rows):
        return sorted({row['applicant'].lastname for row in rows})

    def test_applications_page_tabs(self):
        url = reverse('admin-applications')
        response = self.client.get(url)
        self.assertEqual(self.counts(response), {'': 4, 'regular': 2, 'sk': 2})  # SK: registration + transfer
        self.assertContains(response, 'class="voter-switch"')
        self.assertEqual(self.names(self.client.get(url, {'voter': 'sk'}).context['page_obj']), ['Youth'])
        self.assertEqual(self.names(self.client.get(url, {'voter': 'regular'}).context['page_obj']), ['Adult', 'Senior'])

    def test_tabs_work_with_other_filters_and_keep_them(self):
        url = reverse('admin-applications')
        response = self.client.get(url, {'voter': 'sk', 'status': 'PENDING'})
        rows = list(response.context['page_obj'])
        self.assertEqual([(row['type'], row['applicant'].lastname) for row in rows], [('NEW', 'Youth')])
        self.assertContains(response, 'name="voter" value="sk"')  # the filter form keeps the tab
        regular_tab = next(tab for tab in response.context['voter_tabs'] if tab['code'] == 'regular')
        self.assertIn('status=PENDING', regular_tab['url'])         # the tab keeps the filters
        self.assertIn('voter=regular', regular_tab['url'])
        self.assertNotIn('page=', regular_tab['url'])

    def test_unknown_tab_shows_everything(self):
        response = self.client.get(reverse('admin-applications'), {'voter': 'nope'})
        self.assertEqual(len(response.context['page_obj']), 4)

    def test_applicants_page_tabs(self):
        Applicant.objects.filter(pk=self.youth.pk).update(status='APPROVED')  # this page lists approved applicants
        url = reverse('admin-applicants')
        response = self.client.get(url)
        self.assertEqual(self.counts(response), {'': 4, 'regular': 2, 'sk': 2})
        self.assertEqual(self.names(self.client.get(url, {'voter': 'sk'}).context['history_rows']), ['Youth'])
        response = self.client.get(url, {'voter': 'regular', 'application_type': 'NEW'})
        self.assertEqual(self.names(response.context['history_rows']), ['Adult', 'Senior'])

    def test_barangay_page_tabs(self):
        url = reverse('barangay_applicants', args=[self.brgy.pk])
        response = self.client.get(url)
        self.assertEqual(self.counts(response), {'': 2, 'regular': 2, 'sk': 0})  # only approved and verified
        Applicant.objects.filter(pk=self.youth.pk).update(status='APPROVED')
        response = self.client.get(url, {'voter': 'sk'})
        self.assertEqual([a.lastname for a in response.context['applicants']], ['Youth'])
        self.assertEqual(self.counts(response), {'': 3, 'regular': 2, 'sk': 1})
        type_counts = {tab['code']: tab['count'] for tab in response.context['application_type_tabs']}
        self.assertEqual(type_counts['TRANSFER'], 1)                       # type tabs follow the SK tab
        self.assertContains(response, 'application_type=TRANSFER&amp;voter=sk')

    def test_turning_18_moves_an_applicant_to_regular(self):
        with patch('Applicants.eligibility.today', new=lambda: date(2031, 5, 8)):  # the youth is 19 by then
            response = self.client.get(reverse('admin-applications'), {'voter': 'sk'})
            self.assertEqual(len(response.context['page_obj']), 0)
