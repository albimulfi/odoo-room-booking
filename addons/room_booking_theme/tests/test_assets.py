from odoo.modules.module import get_manifest
from odoo.tests import tagged
from odoo.tests.common import HttpCase, TransactionCase
from odoo.tools import file_open


@tagged('post_install', '-at_install')
class TestThemeAssets(TransactionCase):

    def test_asset_files_exist(self):
        for paths in get_manifest('room_booking_theme')['assets'].values():
            for path in paths:
                if isinstance(path, tuple):
                    path = path[1]
                with file_open(path, 'rb') as handle:
                    self.assertTrue(handle.read(), path)


@tagged('post_install', '-at_install')
class TestThemeFavicon(HttpCase):

    def test_login_page_uses_ruangin_favicon(self):
        res = self.url_open('/web/login')
        self.assertEqual(res.status_code, 200)
        self.assertIn('/room_booking_theme/static/img/favicon.ico', res.text)
        self.assertNotIn('/web/static/img/favicon.ico', res.text)
        for path in ('favicon.ico', 'favicon.svg', 'favicon-32.png'):
            icon = self.url_open('/room_booking_theme/static/img/' + path)
            self.assertEqual(icon.status_code, 200, path)