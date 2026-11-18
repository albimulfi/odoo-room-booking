import json

from odoo.tests import HttpCase, tagged


@tagged('post_install', '-at_install')
class TestRoomBookingApiAuth(HttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.password = 'Rahasia#12345'
        cls.user = cls.env['res.users'].create({
            'name': 'Mahasiswa API',
            'login': 'mhs_api@kampus.test',
            'password': cls.password,
            'groups_id': [(6, 0, [cls.env.ref('room_booking.group_room_booking_user').id])],
        })

    def _post(self, path, payload, content_type='application/json'):
        return self.url_open(
            path, data=json.dumps(payload), headers={'Content-Type': content_type})

    def _login(self, password=None):
        return self._post('/api/v1/auth/login', {
            'login': self.user.login,
            'password': password or self.password,
            'db': self.env.cr.dbname,
        })

    def test_ping(self):
        res = self.url_open('/api/v1/ping')
        self.assertEqual(res.status_code, 200)
        self.assertTrue(res.json()['ok'])

    def test_login_ok_then_me(self):
        res = self._login()
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()['data']['login'], self.user.login)
        me = self.url_open('/api/v1/me')
        self.assertEqual(me.status_code, 200)
        self.assertEqual(me.json()['data']['id'], self.user.id)

    def test_login_wrong_password(self):
        res = self._login(password='salah')
        self.assertEqual(res.status_code, 401)
        self.assertEqual(res.json()['error']['code'], 'invalid_credentials')

    def test_me_requires_login_and_does_not_redirect(self):
        res = self.url_open('/api/v1/me', allow_redirects=False)
        self.assertEqual(res.status_code, 401)
        self.assertEqual(res.json()['error']['code'], 'unauthorized')

    def test_login_requires_json_content_type(self):
        res = self._post('/api/v1/auth/login', {'login': 'x', 'password': 'y'},
                         content_type='text/plain')
        self.assertEqual(res.status_code, 415)

    def test_logout_ends_session(self):
        self._login()
        self.assertEqual(self.url_open('/api/v1/auth/logout', data=json.dumps({}),
                                       headers={'Content-Type': 'application/json'}).status_code, 200)
        self.assertEqual(self.url_open('/api/v1/me', allow_redirects=False).status_code, 401)