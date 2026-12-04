"""NEW applications: labelled in the list until an officer opens them; the sidebar badge counts them."""
from datetime import date

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from Applicants.models import Applicant, ApplicantTransferRequest, Barangay


@override_settings(PAGE_RATE_LIMIT_REQUESTS=0,
                   STORAGES={'default': {'BACKEND': 'django.core.files.storage.InMemoryStorage'},
                             'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'}})
class NewApplicationBadgeTests(TestCase):
    def setUp(self):
        self.client.force_login(get_user_model().objects.create_superuser(username='badgeadmin', password='x'))
        self.brgy = Barangay.objects.create(name='Agol')

    def make(self, status='PENDING', name='Reyes', seen=False):
        return Applicant.objects.create(lastname=name, firstname='Ana', age=26, sex='Female', birthdate=date(2000, 1, 2),
                                        birthplace='X', phone='09171234567', brgy=self.brgy, status=status,
                                        viewed_at=timezone.now() if seen else None)

    def dashboard(self):
        return self.client.get(reverse('dashboard'))

    def test_hidden_when_nothing_is_new(self):
        self.make(seen=True)
        response = self.dashboard()
        self.assertEqual(response.context['pending_applications'], 0)
        self.assertContains(response, 'title="0 new applications" hidden>', count=2)  # there, but hidden

    def test_counts_every_kind_of_new_application(self):
        applicant = self.make()
        ApplicantTransferRequest.objects.create(applicant=applicant, current_brgy=self.brgy, new_brgy=self.brgy,
                                                status='PENDING')
        self.make(name='Seen', seen=True)
        response = self.dashboard()
        self.assertEqual(response.context['pending_applications'], 2)
        self.assertContains(response, 'title="2 new applications">2<', count=2)  # desktop and phone menus

    def test_list_labels_new_rows_until_opened(self):
        applicant = self.make()
        listing = self.client.get(reverse('admin-applications'))
        self.assertContains(listing, 'class="application-row-new"')
        self.assertContains(listing, '>NEW</span>')
        self.client.get(reverse('admin-application-new-detail', args=[applicant.pk]))   # the officer opens it
        applicant.refresh_from_db()
        self.assertIsNotNone(applicant.viewed_at)
        listing = self.client.get(reverse('admin-applications'))
        self.assertNotContains(listing, 'class="application-row-new"')
        self.assertEqual(listing.context['pending_applications'], 0)

    def test_opening_again_keeps_the_first_time(self):
        applicant = self.make()
        url = reverse('admin-application-new-detail', args=[applicant.pk])
        self.client.get(url)
        first = Applicant.objects.get(pk=applicant.pk).viewed_at
        self.client.get(url)
        self.assertEqual(Applicant.objects.get(pk=applicant.pk).viewed_at, first)

    def test_request_detail_marks_it_seen(self):
        applicant = self.make(seen=True)
        transfer = ApplicantTransferRequest.objects.create(applicant=applicant, current_brgy=self.brgy,
                                                           new_brgy=self.brgy, status='PENDING')
        self.assertEqual(self.dashboard().context['pending_applications'], 1)
        self.client.get(reverse('admin-application-transfer-detail', args=[transfer.pk]))
        self.assertEqual(self.dashboard().context['pending_applications'], 0)

    def test_large_numbers_are_shortened(self):
        Applicant.objects.bulk_create([
            Applicant(lastname=f'L{n}', firstname='A', age=20, sex='Male', birthdate=date(2000, 1, 2), birthplace='X',
                      phone='09171234567', brgy=self.brgy, status='PENDING') for n in range(100)])
        self.assertContains(self.dashboard(), '>99+<', count=2)

    def test_public_pages_do_not_count(self):
        self.make()
        self.assertNotIn('pending_applications', self.client.get('/').context or {})

    def test_badge_refreshes_itself(self):
        url = reverse('admin-pending-count')
        response = self.dashboard()
        self.assertContains(response, f'data-pending-url="{url}"')
        self.assertContains(response, 'js/pending-badge.js')
        self.assertEqual(self.client.get(url).json(), {'pending': 0})
        self.make()
        self.assertEqual(self.client.get(url).json(), {'pending': 1})
        self.assertIn('no-cache', self.client.get(url)['Cache-Control'])

    def test_count_is_for_administrators_only(self):
        url = reverse('admin-pending-count')
        self.client.logout()
        self.assertEqual(self.client.get(url).status_code, 302)          # sent to sign in
        staff = get_user_model().objects.create_user(username='badgestaff', password='x', is_staff=True)
        self.client.force_login(staff)
        self.assertEqual(self.client.get(url).status_code, 403)

    @override_settings(PAGE_RATE_LIMIT_REQUESTS=1, PAGE_RATE_LIMIT_SECONDS=60)
    def test_refreshing_does_not_use_up_the_page_limit(self):
        from django.core.cache import cache
        cache.clear()
        url = reverse('admin-pending-count')
        for _ in range(5):
            self.assertEqual(self.client.get(url).status_code, 200)


@override_settings(PAGE_RATE_LIMIT_REQUESTS=0, REQUIRE_ID_TYPE_AND_SELFIE=False,
                   STORAGES={'default': {'BACKEND': 'django.core.files.storage.InMemoryStorage'},
                             'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'}})
class WalkInIsNotNewTests(TestCase):
    def test_walk_in_registration_is_already_seen(self):
        from django.core.files.uploadedfile import SimpleUploadedFile
        self.client.force_login(get_user_model().objects.create_superuser(username='walkinnew', password='x'))
        brgy = Barangay.objects.create(name='Agol')
        response = self.client.post('/comelec/walk-in/new/', {
            'lastname': 'Diaz', 'firstname': 'Maria', 'middlename': '', 'birthdate': '2000-01-02', 'sex': 'Female',
            'civil_status': 'Single', 'birthplace': 'X', 'brgy': brgy.pk, 'phone': '09170000000', 'email': '',
            'pwd_status': 'NO', 'citizenship_status': 'BY_BIRTH', 'father': '', 'mother': '',
            'valid_id_document': SimpleUploadedFile('id.pdf', b'%PDF-1.7 test', content_type='application/pdf')})
        self.assertEqual(response.status_code, 302, getattr(response, 'content', b'')[:300])
        self.assertIsNotNone(Applicant.objects.get().viewed_at)


@override_settings(PAGE_RATE_LIMIT_REQUESTS=0,
                   STORAGES={'default': {'BACKEND': 'django.core.files.storage.InMemoryStorage'},
                             'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'}})
class SidebarLinkTests(TestCase):
    def test_menu_links_are_plain_and_in_order(self):
        self.client.force_login(get_user_model().objects.create_superuser(username='menuadmin', password='x'))
        html = self.client.get(reverse('dashboard')).content.decode()
        for name in ('dashboard', 'admin-applications', 'admin-applicants', 'admin-walk-in', 'admin-reports'):
            self.assertIn(f'href="{reverse(name)}"', html, name)
        self.assertNotIn('href=\\"', html)
        self.assertLess(html.index(f'href="{reverse("admin-applications")}"'), html.index(f'href="{reverse("admin-applicants")}"'))
        for url in (reverse('admin-applicants'), reverse('admin-applications')):
            self.assertEqual(self.client.get(url).status_code, 200, url)
