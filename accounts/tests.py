from django.test import TestCase
from django.urls import reverse
from django.contrib.auth import get_user_model

User = get_user_model()

VALID_REGISTER_DATA = {
    'username': 'newplantuser',
    'first_name': 'Ada',
    'last_name': 'Lovelace',
    'email': 'ada@example.com',
    'phone_number': '5551234567',
    'password1': 'S0meStrongPass!',
    'password2': 'S0meStrongPass!',
}


class RegisterViewTests(TestCase):
    def test_get_renders_empty_form(self):
        response = self.client.get(reverse('register'))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'accounts/register.html')
        self.assertContains(response, '<form')

    def test_valid_post_creates_user_and_logs_in(self):
        response = self.client.post(reverse('register'), data=VALID_REGISTER_DATA)

        self.assertEqual(response.status_code, 302)
        self.assertRedirects(response, reverse('home'))

        user = User.objects.get(username='newplantuser')
        self.assertEqual(user.first_name, 'Ada')
        self.assertEqual(user.last_name, 'Lovelace')
        self.assertEqual(user.email, 'ada@example.com')
        self.assertTrue(user.check_password('S0meStrongPass!'))

        # The redirect target requires login, so a 200 here confirms the
        # register view actually logged the new user in.
        home_response = self.client.get(reverse('home'))
        self.assertEqual(home_response.status_code, 200)

    def test_mismatched_passwords_do_not_create_user(self):
        data = {**VALID_REGISTER_DATA, 'password2': 'SomethingElse!'}
        response = self.client.post(reverse('register'), data=data)

        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(username='newplantuser').exists())
        self.assertIn('password2', response.context['form'].errors)

    def test_missing_required_field_does_not_create_user(self):
        data = {**VALID_REGISTER_DATA, 'email': ''}
        response = self.client.post(reverse('register'), data=data)

        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(username='newplantuser').exists())
        self.assertFormError(response, 'form', 'email', 'This field is required.')

    def test_duplicate_username_does_not_create_second_user(self):
        User.objects.create_user(username='newplantuser', password='S0meStrongPass!')

        response = self.client.post(reverse('register'), data=VALID_REGISTER_DATA)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(User.objects.filter(username='newplantuser').count(), 1)


class LoginViewTests(TestCase):
    def setUp(self):
        self.password = 'S0meStrongPass!'
        self.user = User.objects.create_user(username='plantfan', password=self.password)

    def test_get_renders_empty_form(self):
        response = self.client.get(reverse('login'))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'accounts/login.html')

    def test_valid_credentials_log_in_and_redirect_home(self):
        response = self.client.post(reverse('login'), data={
            'username': 'plantfan',
            'password': self.password,
        })
        self.assertRedirects(response, reverse('home'))

        home_response = self.client.get(reverse('home'))
        self.assertEqual(home_response.status_code, 200)

    def test_invalid_password_does_not_log_in(self):
        response = self.client.post(reverse('login'), data={
            'username': 'plantfan',
            'password': 'wrong-password',
        })
        self.assertEqual(response.status_code, 200)

        home_response = self.client.get(reverse('home'))
        self.assertEqual(home_response.status_code, 302)  # login_required kicks the anonymous user out


class LogoutViewTests(TestCase):
    def test_logout_clears_session_and_redirects_home(self):
        user = User.objects.create_user(username='plantfan', password='S0meStrongPass!')
        self.client.force_login(user)

        response = self.client.get(reverse('logout'))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse('home'))

        # 'home' itself requires login, so a second redirect confirms logout worked.
        home_response = self.client.get(reverse('home'))
        self.assertEqual(home_response.status_code, 302)
