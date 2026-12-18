from django.contrib.auth import get_user_model
from django.test import override_settings
from rest_framework.test import APITestCase

User = get_user_model()


class FitYavApiSecurityTests(APITestCase):
    def setUp(self):
        self.user_a = User.objects.create_user(username='a@fityav.ec', email='a@fityav.ec', password='PasswordA123!')
        self.user_b = User.objects.create_user(username='b@fityav.ec', email='b@fityav.ec', password='PasswordB123!')

    def _login(self, email, password):
        return self.client.post('/api/auth/login', {'email': email, 'password': password}, format='json')

    def test_register_hashes_password_with_bcrypt(self):
        res = self.client.post(
            '/api/auth/register',
            {'name': 'Nuevo Usuario', 'email': 'nuevo@fityav.ec', 'password': 'Password123!'},
            format='json',
        )
        self.assertEqual(res.status_code, 201)
        user = User.objects.get(email='nuevo@fityav.ec')
        self.assertTrue(user.password.startswith('bcrypt_sha256$'))

    def test_login_and_crud_with_search_and_owner_permission(self):
        login_a = self._login('a@fityav.ec', 'PasswordA123!')
        self.assertEqual(login_a.status_code, 200)
        token_a = login_a.data['access_token']
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {token_a}')

        bad_res = self.client.post(
            '/api/records/cardio_records',
            {'activity_name': '', 'duration_min': -5, 'distance_km': 2, 'calories': 100, 'intensity': 'Media'},
            format='json',
        )
        self.assertEqual(bad_res.status_code, 400)
        self.assertIn('errors', bad_res.data)

        created = self.client.post(
            '/api/records/cardio_records',
            {'activity_name': 'Trote Parque', 'duration_min': 30, 'distance_km': 4.5, 'calories': 320, 'intensity': 'Media'},
            format='json',
        )
        self.assertEqual(created.status_code, 201)
        record_id = created.data['data']['id']

        found = self.client.get('/api/records/cardio_records?q=Parque')
        self.assertEqual(len(found.data['data']), 1)

        login_b = self._login('b@fityav.ec', 'PasswordB123!')
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {login_b.data['access_token']}")
        forbidden = self.client.delete(f'/api/records/cardio_records/{record_id}')
        self.assertEqual(forbidden.status_code, 403)

    @override_settings(AXES_FAILURE_LIMIT=3)
    def test_axes_locks_out_after_failed_attempts(self):
        for _ in range(2):
            r = self._login('a@fityav.ec', 'incorrecta')
            self.assertEqual(r.status_code, 401)
        locked = self._login('a@fityav.ec', 'incorrecta')
        self.assertEqual(locked.status_code, 429)