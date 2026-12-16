from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse


class UserAuthenticationTests(TestCase):
    def test_profile_is_created_automatically_for_new_user(self):
        user = User.objects.create_user(
            username='admin4',
            password='StrongPass123!',
            email='admin4@example.com',
        )

        self.assertTrue(hasattr(user, 'profile'))
        self.assertEqual(user.profile.role, 'author')

    def test_registration_creates_authenticated_user(self):
        response = self.client.post(
            reverse('users:register'),
            {
                'username': 'author2',
                'last_name': 'Иванов',
                'first_name': 'Иван',
                'email': 'author2@example.com',
                'password1': 'StrongPass123!',
                'password2': 'StrongPass123!',
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertTrue(User.objects.filter(username='author2').exists())
        self.assertIn('_auth_user_id', self.client.session)

    def test_profile_requires_authentication(self):
        response = self.client.get(reverse('users:profile'))

        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse('users:login'), response.url)

    def test_user_can_edit_profile_details_without_changing_role(self):
        user = User.objects.create_user(
            username='profile_editor',
            password='StrongPass123!',
            first_name='Старое',
            last_name='Имя',
            email='old@example.com',
        )
        self.client.force_login(user)

        response = self.client.post(
            reverse('users:edit_profile'),
            {
                'first_name': 'Новое',
                'last_name': 'Фамилия',
                'email': 'new@example.com',
            },
        )

        user.refresh_from_db()
        self.assertEqual(response.status_code, 302)
        self.assertEqual(user.first_name, 'Новое')
        self.assertEqual(user.last_name, 'Фамилия')
        self.assertEqual(user.email, 'new@example.com')
        self.assertEqual(user.profile.role, 'author')

    def test_profile_edit_rejects_invalid_email(self):
        user = User.objects.create_user(
            username='invalid_email_profile',
            password='StrongPass123!',
            email='old@example.com',
        )
        self.client.force_login(user)

        response = self.client.post(
            reverse('users:edit_profile'),
            {
                'first_name': 'Имя',
                'last_name': 'Фамилия',
                'email': 'not-an-email',
            },
        )

        user.refresh_from_db()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(user.email, 'old@example.com')

    def test_logout_requires_post(self):
        User.objects.create_user(username='author3', password='StrongPass123!')
        self.client.login(username='author3', password='StrongPass123!')

        get_response = self.client.get(reverse('users:logout'))
        post_response = self.client.post(reverse('users:logout'))

        self.assertEqual(get_response.status_code, 405)
        self.assertEqual(post_response.status_code, 302)
