from django.contrib.auth.models import User
from django.core import mail
from django.test import TestCase, override_settings

from .models import UserAddress

SIGNUP = {'username': 'mona', 'email': 'mona@example.com', 'password1': 'Str0ng-pass-1', 'password2': 'Str0ng-pass-1'}


class SignupTests(TestCase):
    @override_settings(REQUIRE_EMAIL_ACTIVATION=False)
    def test_signs_in_at_once_without_email(self):
        self.assertRedirects(self.client.post('/accounts/signup/', SIGNUP), '/')
        self.assertIn('_auth_user_id', self.client.session)

    @override_settings(REQUIRE_EMAIL_ACTIVATION=True)
    def test_activation_code(self):
        self.client.post('/accounts/signup/', SIGNUP)
        user = User.objects.get()
        self.assertEqual(mail.outbox[0].to, ['mona@example.com'])
        self.assertIn(user.profile.code, mail.outbox[0].body)
        self.client.post('/accounts/mona/activate', {'code': 'nope'})
        user.refresh_from_db()
        self.assertFalse(user.is_active)
        self.client.post('/accounts/mona/activate', {'code': user.profile.code})
        user.refresh_from_db()
        self.assertTrue(user.is_active)


class AccountTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user('mona')
        self.client.force_login(self.user)

    def test_add_and_delete_address(self):
        self.client.post('/accounts/profile/', {
            'form': 'address', 'address-type': 'Home', 'address-city': 'Cairo', 'address-region': 'Maadi',
            'address-street': 'Street 9'})
        address = UserAddress.objects.get()
        self.assertEqual(address.user, self.user)
        self.client.post(f'/accounts/profile/address/{address.id}/delete')
        self.assertFalse(UserAddress.objects.exists())

    def test_dashboard_is_for_staff(self):
        self.assertEqual(self.client.get('/accounts/dashboard').status_code, 302)
        User.objects.update(is_staff=True)
        self.assertEqual(self.client.get('/accounts/dashboard').status_code, 200)
