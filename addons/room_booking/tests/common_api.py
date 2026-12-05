import json
from urllib.parse import urlencode

from odoo.tests import HttpCase

API_PASSWORD = 'Rahasia#12345'
INTERNAL_GROUP = 'room_booking.group_room_booking_user'
PORTAL_GROUP = 'room_booking.group_room_booking_portal'


class ApiHttpCase(HttpCase):
    """Pembantu untuk menguji API lewat HTTP sungguhan.
    `api_user_group` menentukan jenis pengguna bawaan; subkelas dapat menggantinya (mis. portal)."""

    api_user_group = INTERNAL_GROUP

    @classmethod
    def create_api_user(cls, name, login, group=None):
        group = group or cls.api_user_group
        return cls.env['res.users'].with_context(no_reset_password=True).create({
            'name': name, 'login': login, 'password': API_PASSWORD,
            'groups_id': [(6, 0, [cls.env.ref(group).id])],
        })

    def api_login(self, user):
        res = self.api_post('/api/v1/auth/login', {
            'login': user.login, 'password': API_PASSWORD, 'db': self.env.cr.dbname})
        self.assertEqual(res.status_code, 200, res.text)

    def api_get(self, path, **params):
        url = path + ('?' + urlencode(params) if params else '')
        return self.url_open(url, allow_redirects=False)

    def api_post(self, path, payload=None):
        return self.url_open(
            path, data=json.dumps(payload or {}), headers={'Content-Type': 'application/json'})

    def api_delete(self, path):
        return self.opener.delete(
            self.base_url() + path, data=json.dumps({}),
            headers={'Content-Type': 'application/json'}, timeout=12)
    