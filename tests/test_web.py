from odoo.tests import HttpCase, tagged


@tagged('post_install', '-at_install')
class TestRoomBookingWebShell(HttpCase):

    def test_app_shell_is_served(self):
        res = self.url_open('/booking')
        self.assertEqual(res.status_code, 200)
        self.assertIn('text/html', res.headers['Content-Type'])
        self.assertIn('Reservasi Ruangan', res.text)
        self.assertNotIn('{{VERSION}}', res.text)

    def test_static_files_are_reachable(self):
        for name in ('app.css', 'api.js', 'core.js', 'util.js', 'view-auth.js',
                     'view-rooms.js', 'view-new.js', 'view-bookings.js', 'main.js'):
            res = self.url_open('/room_booking/static/web/' + name)
            self.assertEqual(res.status_code, 200, name)