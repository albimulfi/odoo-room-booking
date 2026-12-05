from odoo import http
from odoo.tests import HttpCase, tagged

PASSWORD = 'Rahasia#12345'


@tagged('post_install', '-at_install')
class TestPortalRedirect(HttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        Users = cls.env['res.users'].with_context(no_reset_password=True)

        def make(login, group_xmlid):
            return Users.create({
                'name': login, 'login': login, 'password': PASSWORD,
                'groups_id': [(6, 0, [cls.env.ref(group_xmlid).id])]})

        cls.student = make('mhs_redirect@kampus.test', 'room_booking.group_room_booking_portal')
        cls.lecturer = make('dosen_redirect@kampus.test', 'room_booking.group_room_booking_user')

    def _open(self, path):
        return self.url_open(path, allow_redirects=False)

    def _post_login(self, user):
        self.authenticate(None, None)   # sesi anonim, supaya token CSRF dapat dibuat
        return self.url_open('/web/login', data={
            'login': user.login, 'password': PASSWORD, 'csrf_token': http.Request.csrf_token(self),
        }, allow_redirects=False)

    def test_portal_student_is_sent_from_backend_urls_to_the_booking_app(self):
        self.authenticate(self.student.login, PASSWORD)
        for path in ('/web', '/'):
            res = self._open(path)
            self.assertEqual(res.status_code, 303, path)
            self.assertTrue(res.headers['Location'].endswith('/booking'), res.headers['Location'])

    def test_portal_student_lands_on_the_booking_app_after_web_login(self):
        res = self._post_login(self.student)
        self.assertEqual(res.status_code, 303)
        self.assertTrue(res.headers['Location'].endswith('/booking'), res.headers['Location'])

    def test_internal_user_still_lands_on_the_backend_after_web_login(self):
        res = self._post_login(self.lecturer)
        self.assertEqual(res.status_code, 303)
        self.assertTrue(res.headers['Location'].endswith('/web'), res.headers['Location'])