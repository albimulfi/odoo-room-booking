from unittest.mock import patch

from odoo.tests import HttpCase, tagged, re

from odoo.addons.room_booking_web.controllers import web


@tagged('post_install', '-at_install')
class TestRoomBookingWebShell(HttpCase):

    def test_app_shell_is_served(self):
        res = self.url_open('/booking')
        self.assertEqual(res.status_code, 200)
        self.assertIn('text/html', res.headers['Content-Type'])
        self.assertIn('RuangIn', res.text)
        self.assertNotIn('{{VERSION}}', res.text)

    def test_every_asset_in_the_shell_is_reachable(self):
        html = self.url_open('/booking').text
        paths = re.findall(r'(?:src|href)="(/room_booking_web/static/web/[^"?]+)', html)
        self.assertGreaterEqual(len(paths), 10)   # 1 CSS + 8 JS
        for path in paths:
            res = self.url_open(path)
            self.assertEqual(res.status_code, 200, path)

    def test_schedule_page_script_is_in_the_shell(self):
        self.assertIn('view-schedule.js', self.url_open('/booking').text)

    def test_display_page_script_is_in_the_shell(self):
        self.assertIn('view-display.js', self.url_open('/booking').text)

    def test_home_page_script_is_in_the_shell(self):
        self.assertIn('view-home.js', self.url_open('/booking').text)

    def test_stylesheet_has_a_color_for_every_booking_state(self):
        css = self.url_open('/room_booking_web/static/web/app.css').text
        for state in ('draft', 'submitted', 'approved', 'done', 'rejected', 'cancelled', 'no_show'):
            self.assertIn('.badge.%s' % state, css)

    def test_shell_has_skip_link_and_labelled_navigation(self):
        html = self.url_open('/booking').text
        self.assertIn('id="skip-link"', html)
        self.assertIn('aria-label="Menu utama"', html)
        self.assertIn('name="theme-color"', html)

    def test_shared_state_helpers_are_served(self):
        script = self.url_open('/room_booking_web/static/web/core.js').text
        for helper in ('RB.loading', 'RB.emptyState', 'RB.showError', 'RB.handleError'):
            self.assertIn(helper, script)

    def test_stylesheet_styles_room_card_status_note_and_danger_button(self):
        css = self.url_open('/room_booking_web/static/web/app.css').text
        for selector in ('.room-meta', '.status-note', '.btn.danger', '.booking.approved'):
            self.assertIn(selector, css)

    def _keep_version_cache(self):
        saved = list(web._version_cache)
        self.addCleanup(lambda: web._version_cache.__setitem__(slice(None), saved))

    def test_asset_version_is_computed_once_outside_dev_mode(self):
        self._keep_version_cache()
        web._version_cache[:] = []
        with patch.object(web, '_dev_mode', return_value=False):
            first = web._asset_version()
            self.assertTrue(first.isdigit())
            with patch.object(web.os, 'listdir', side_effect=AssertionError('dihitung ulang')):
                self.assertEqual(web._asset_version(), first)

    def test_asset_version_is_recomputed_in_dev_mode(self):
        self._keep_version_cache()
        web._version_cache[:] = ['sudah-ada']
        with patch.object(web, '_dev_mode', return_value=True), \
                patch.object(web.os, 'listdir', return_value=[]):
            self.assertEqual(web._asset_version(), '0')


@tagged('post_install', '-at_install')
class TestRoomBookingWebFavicon(HttpCase):

    def test_shell_declares_ruangin_icons_and_they_are_served(self):
        html = self.url_open('/booking').text
        for rel in ('icon', 'shortcut icon', 'apple-touch-icon'):
            self.assertIn('rel="%s"' % rel, html)
        self.assertNotIn('/web/static/img/favicon.ico', html)
        for path in re.findall(r'<link rel="[^"]*icon[^"]*"[^>]*href="([^"]+)"', html):
            res = self.url_open(path)
            self.assertEqual(res.status_code, 200, path)